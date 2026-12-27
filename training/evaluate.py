"""Score the validation-selected checkpoint on every held-out spelling."""

import argparse
import json
import math
from pathlib import Path

import torch
from torch.nn.functional import cross_entropy

from naamkaran.model import NameGenerator
from training.train import BOUNDARY, PAD, batches, load_split


@torch.inference_mode()
def score(model, data, batch_size=1024):
    """Score all symbols for likelihood and only subsequent letters for accuracy."""
    model.eval()
    nll = 0.0
    names = symbols = letters = correct = sequences = 0
    for x, g, y in batches(data, batch_size, "cpu"):
        logits, _ = model(x, g, None)
        losses = cross_entropy(
            logits.transpose(1, 2), y, ignore_index=PAD, reduction="none"
        )
        nll += losses.double().sum().item()
        names += len(y)
        symbols += int(y.ne(PAD).sum())
        # The public generator is given the first letter. Score each subsequent
        # character with its true prefix, and require the stop for a full match.
        targets = y[:, 1:]
        hit = logits[:, 1:].argmax(dim=-1).eq(targets)
        spelled = targets.ne(PAD) & targets.ne(BOUNDARY)
        correct += int((hit & spelled).sum())
        letters += int(spelled.sum())
        sequences += int((hit | targets.eq(PAD)).all(1).sum())
    if names != len(data[0]) or letters + 2 * names != symbols:
        raise ValueError("Incomplete or malformed test set")
    return {
        "names": names,
        "symbols_including_end": symbols,
        "nats_per_name": nll / names,
        "nats_per_symbol": nll / symbols,
        "bits_per_symbol": nll / symbols / math.log(2),
        "perplexity": math.exp(nll / symbols),
        "continuation_characters": letters,
        "correct_characters": correct,
        "next_character_accuracy": correct / letters,
        "correct_continuations_including_stop": sequences,
        "exact_continuation_accuracy": sequences / names,
    }


def evaluate(folder: Path, output: Path, batch_size=1024):
    """Load the best weights on CPU and save aggregate test results."""
    config = json.loads((output / "config.json").read_text())
    if config["data"] != json.loads((folder / "split.json").read_text()):
        raise ValueError("The checkpoint and test split come from different data")
    history = json.loads((output / "history.json").read_text())
    selected = min(history, key=lambda entry: entry["validation"])
    mode = config["data"]["spelling_only"]
    model = NameGenerator(BOUNDARY + 1, 1 if mode else 2, 100, BOUNDARY + 1)
    model.load_state_dict(
        torch.load(output / "naamkaran.pt", map_location="cpu", weights_only=True)
    )
    data = load_split(folder, "test", mode)
    results = score(model, data, batch_size)
    if results["names"] != config["data"]["sizes"]["test"]:
        raise ValueError("Test count differs from the split")
    report = {"selected": selected, "test": results}
    (output / "metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.folder, args.output), indent=2))  # noqa: T201
