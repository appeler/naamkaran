"""Train the character LSTM and select a checkpoint using validation loss alone."""

import argparse
import json
import logging
import math
import string
import time
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
import torch
from torch.nn.functional import cross_entropy

from naamkaran.model import NameGenerator

LETTERS = " '-" + string.ascii_uppercase + string.ascii_lowercase
INDEX = {letter: i for i, letter in enumerate(LETTERS)}
# The last input embedding starts a name. The last output class ends it.
BOUNDARY = len(LETTERS)
PAD = -100
LOGGER = logging.getLogger(__name__)


def encode(
    names: list[str], genders: list[str | None]
) -> tuple[torch.Tensor, torch.Tensor]:
    """Encode a start, each character, and an end with padding outside the alphabet."""
    values = np.full((len(names), max(map(len, names)) + 2), PAD, dtype=np.int64)
    for i, name in enumerate(names):
        values[i, : len(name) + 2] = [BOUNDARY, *map(INDEX.__getitem__, name), BOUNDARY]
    codes = {"F": 0, "M": 1, None: 0}
    return torch.from_numpy(values), torch.tensor([codes[g] for g in genders])


def load_split(
    folder: Path, key: str, spelling_only: bool
) -> tuple[torch.Tensor, torch.Tensor]:
    """Require explicit agreement between the labels and the conditioning mode."""
    data = pq.read_table(folder / f"{key}.parquet").to_pydict()
    labels = data["gender"]
    if any((label is None) != spelling_only for label in labels):
        raise ValueError("Gender labels do not match the training mode")
    return encode(data["name_first"], labels)


def batches(data, batch_size, device, *, shuffle=False):
    """Keep the final partial batch, grouping similar lengths to limit padding."""
    names, labels = data
    lengths = names.ne(PAD).sum(1)
    order = torch.randperm(len(names)) if shuffle else torch.arange(len(names))
    order = order[lengths[order].argsort(stable=True)]
    groups = order.split(batch_size)
    sequence = torch.randperm(len(groups)).tolist() if shuffle else range(len(groups))
    for i in sequence:
        ids = groups[i]
        length = int(lengths[ids[-1]])
        rows = names[ids, :length]
        # Never feed a negative padding index to an embedding. The unidirectional
        # LSTM cannot use these trailing inputs to predict earlier characters.
        yield (
            rows[:, :-1].clamp_min(0).to(device),
            labels[ids].to(device),
            rows[:, 1:].to(device),
        )


def epoch_loss(model, data, batch_size, device, optimizer=None):
    """Return negative log likelihood per observed symbol, including the end."""
    training = optimizer is not None
    model.train(training)
    total = torch.zeros(2, device=device)
    with torch.set_grad_enabled(training):
        for x, g, y in batches(data, batch_size, device, shuffle=training):
            if training:
                optimizer.zero_grad(set_to_none=True)
            logits, _ = model(x, g, None)
            loss = cross_entropy(
                logits.flatten(0, 1), y.flatten(), ignore_index=PAD, reduction="sum"
            )
            count = y.ne(PAD).sum()
            if training:
                (loss / count).backward()
                optimizer.step()
            total[0] += loss.detach()
            total[1] += count
    value = (total[0] / total[1]).item()
    if not math.isfinite(value):
        raise ArithmeticError("Nonfinite loss")
    return value


def save_checkpoint(state, path):
    """Keep the last complete checkpoint if writing a new one is interrupted."""
    pending = path.with_suffix(".tmp")
    # Only local state dictionaries are saved. All readers use weights_only=True.
    torch.save(state, pending)  # nosec B614
    pending.replace(path)


def train(
    folder: Path,
    output: Path,
    *,
    device="cpu",
    batch_size=1024,
    epochs=60,
    patience=10,
    seed=42,
):
    """Fit a fresh model, or resume an interrupted run with identical settings."""
    info = json.loads((folder / "split.json").read_text())
    settings = {
        "data": info,
        "seed": seed,
        "batch_size": batch_size,
        "epochs": epochs,
        "patience": patience,
        "device": device,
        "torch": str(torch.__version__),
    }
    output.mkdir(exist_ok=True, parents=True)
    config = output / "config.json"
    if config.exists() and json.loads(config.read_text()) != settings:
        raise ValueError("Choose a new output folder for a different run")
    config.write_text(json.dumps(settings, indent=2) + "\n")
    pq.write_table(pa.table({"token": list(LETTERS)}), output / "vocabulary.parquet")
    torch.manual_seed(seed)
    mode = info["spelling_only"]
    train_set = load_split(folder, "train", mode)
    validation = load_split(folder, "validation", mode)
    classes = len(LETTERS) + 1
    model = NameGenerator(classes, 1 if mode else 2, 100, classes).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.005)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=epochs, eta_min=1e-5
    )
    resume = output / "last.pt"
    history = []
    best_epoch = 0
    best_loss = math.inf
    if resume.exists():
        state = torch.load(resume, map_location="cpu", weights_only=True)
        model.load_state_dict(state["model"])
        optimizer.load_state_dict(state["optimizer"])
        scheduler.load_state_dict(state["scheduler"])
        torch.set_rng_state(state["rng"])
        history, best_epoch, best_loss = (
            state["history"],
            state["best_epoch"],
            state["best_loss"],
        )
        # The checkpoint is authoritative if the final history write was interrupted.
        (output / "history.json").write_text(json.dumps(history, indent=2) + "\n")
    for epoch in range(len(history) + 1, epochs + 1):
        if len(history) - best_epoch >= patience:
            break
        start = time.monotonic()
        loss = epoch_loss(model, train_set, batch_size, device, optimizer)
        val = epoch_loss(model, validation, batch_size, device)
        scheduler.step()
        history.append({"epoch": epoch, "train": loss, "validation": val})
        if val < best_loss:
            best_epoch, best_loss = epoch, val
            save_checkpoint(model.state_dict(), output / "naamkaran.pt")
        save_checkpoint(
            {
                "model": model.state_dict(),
                "optimizer": optimizer.state_dict(),
                "scheduler": scheduler.state_dict(),
                "rng": torch.get_rng_state(),
                "history": history,
                "best_epoch": best_epoch,
                "best_loss": best_loss,
            },
            resume,
        )
        (output / "history.json").write_text(json.dumps(history, indent=2) + "\n")
        LOGGER.info(
            "Epoch %d %.6f validation %.6f best %d (%.1fs)",
            epoch,
            loss,
            val,
            best_epoch,
            time.monotonic() - start,
        )
    return history


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", choices=["cpu", "mps", "cuda"], default="cpu")
    parser.add_argument("--epochs", type=int, default=60)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO)
    train(args.folder, args.output, device=args.device, epochs=args.epochs)
