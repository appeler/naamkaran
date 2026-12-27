"""Core name-generation logic backed by the trained LSTM model."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import pyarrow.parquet as pq
import torch
from safetensors.torch import load_file

from ._resources import resolve_model
from .model import NameGenerator

if TYPE_CHECKING:
    from pathlib import Path


class Naamkaran:
    """Generates names for the given start_letter, end_letter."""

    ATTEMPTS_PER_REQUESTED_NAME = 1_000

    @staticmethod
    def _validate_request(
        start_letter: str | None,
        end_letter: str | None,
        how_many: int,
        max_length: int,
        gender: str | None,
        temperature: float,
        max_attempts: int | None,
    ) -> int:
        """Validate generation controls and return a finite attempt budget."""
        if start_letter is not None and (
            not isinstance(start_letter, str) or len(start_letter) != 1
        ):
            raise ValueError("start_letter must be exactly one character")
        if end_letter is not None and (
            not isinstance(end_letter, str) or len(end_letter) != 1
        ):
            raise ValueError("end_letter must be exactly one character or None")
        if not isinstance(how_many, int) or isinstance(how_many, bool) or how_many < 1:
            raise ValueError("how_many must be a positive integer")
        if (
            not isinstance(max_length, int)
            or isinstance(max_length, bool)
            or max_length < 1
        ):
            raise ValueError("max_length must be a positive integer")
        if gender not in ("F", "M", None):
            raise ValueError("gender must be 'F' or 'M'")
        if (
            not isinstance(temperature, (int, float))
            or isinstance(temperature, bool)
            or not math.isfinite(temperature)
            or temperature <= 0
        ):
            raise ValueError("temperature must be finite and greater than zero")
        if max_attempts is None:
            return how_many * Naamkaran.ATTEMPTS_PER_REQUESTED_NAME
        if (
            not isinstance(max_attempts, int)
            or isinstance(max_attempts, bool)
            or max_attempts < how_many
        ):
            raise ValueError("max_attempts must be an integer at least how_many")
        return max_attempts

    @staticmethod
    def _is_stop_token(token_index: int, vocabulary_size: int) -> bool:
        """Return whether a sampled index is a boundary or reserved token."""
        return token_index >= vocabulary_size

    @staticmethod
    @torch.inference_mode()
    def generate(
        start_letter: str | None,
        end_letter: str | None,
        how_many: int,
        max_length: int,
        gender: str | None,
        temperature: float,
        model_fn: str,
        vocab_fn: str,
        max_attempts: int | None = None,
        *,
        model_dir: str | Path | None = None,
    ) -> list[str]:
        """Generate name-like strings with bounded rejection sampling.

        Args:
            start_letter: First character. Trained spelling models can sample it.
            end_letter: Optional required final character.
            how_many: Number of strings to return.
            max_length: Maximum characters per string.
            gender: ``F`` or ``M`` for a conditional model, or ``None`` for a
                spelling-only checkpoint.
            temperature: Positive softmax sampling temperature.
            model_fn: Model artifact name or local override filename.
            vocab_fn: Vocabulary artifact name or local override filename.
            max_attempts: Maximum candidates to sample before failing. Defaults
                to 1,000 attempts per requested string.
            model_dir: Directory containing both local files. Takes precedence
                over NAAMKARAN_MODEL_DIR. Missing files raise FileNotFoundError.

        Returns:
            Generated name-like strings.

        Raises:
            ValueError: If a generation control is invalid or a requested
                character is outside the model vocabulary.
            RuntimeError: If the requested number of strings cannot be produced
                within ``max_attempts``.
        """
        attempt_budget = Naamkaran._validate_request(
            start_letter,
            end_letter,
            how_many,
            max_length,
            gender,
            temperature,
            max_attempts,
        )
        model_path = resolve_model(model_fn.removeprefix("models/"), model_dir)
        vocab_path = resolve_model(vocab_fn.removeprefix("models/"), model_dir)

        vocab = pq.read_table(vocab_path, columns=["token"])["token"].to_pylist()
        n_letters = len(vocab)
        if (
            not all(isinstance(t, str) and len(t) == 1 for t in vocab)
            or len(set(vocab)) != n_letters
        ):
            raise ValueError("Vocabulary must contain distinct single characters")
        all_letters = "".join(vocab)
        if start_letter is not None and start_letter not in all_letters:
            raise ValueError("start_letter is outside the model vocabulary")
        if end_letter is not None and end_letter not in all_letters:
            raise ValueError("end_letter is outside the model vocabulary")
        device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
        if model_path.endswith(".safetensors"):
            weights = load_file(model_path)
        else:
            weights = torch.load(model_path, map_location="cpu", weights_only=True)
        vocab_size, hidden_size = weights["embedding.weight"].shape
        gender_size = weights["gender_embedding.weight"].shape[0]
        if vocab_size not in {n_letters + 1, n_letters + 2}:
            raise ValueError("Vocabulary and model have different sizes")
        old_checkpoint = vocab_size == n_letters + 2
        if not old_checkpoint and any(
            t is not None and t.isspace() for t in (start_letter, end_letter)
        ):
            raise ValueError("A spelling cannot start or end with whitespace")
        if gender_size not in {1, 2}:
            raise ValueError("Unexpected number of conditioning labels")
        if gender_size == 1 and gender is not None:
            raise ValueError("Use gender=None with a spelling-only checkpoint")
        if gender_size == 2 and gender is None:
            raise ValueError("The conditional model requires gender 'F' or 'M'")
        model = NameGenerator(vocab_size, gender_size, hidden_size, vocab_size)
        model.load_state_dict(weights)
        model.to(device)
        model.eval()

        label = {"F": 0, "M": 1, None: 0}[gender]
        gender_tensor = torch.tensor([label], device=device)
        initial = model.init_hidden(1, device)
        # The published weights have two unused classes and start at the
        # supplied letter. Retrained models read a boundary before that letter.
        if old_checkpoint and start_letter is None:
            raise ValueError("The original model requires start_letter")
        if not old_checkpoint and start_letter is not None:
            start = torch.tensor([[n_letters]], device=device)
            _, initial = model(start, gender_tensor, initial)

        generated_names = []
        for _ in range(attempt_budget):
            hidden = initial
            token = (
                n_letters if start_letter is None else all_letters.index(start_letter)
            )
            generated_name = start_letter or ""
            for _ in range(max_length - len(generated_name)):
                inputs = torch.tensor([[token]], device=device)
                output, hidden = model(inputs, gender_tensor, hidden)
                probs = torch.softmax(output[0, -1] / temperature, dim=-1)
                token = int(torch.multinomial(probs, 1).item())
                # The original training targets had no end marker. Preserve
                # the published model's first-word convention only for it.
                if Naamkaran._is_stop_token(token, n_letters) or (
                    old_checkpoint and all_letters[token] == " "
                ):
                    break
                generated_name += all_letters[token]

            if not old_checkpoint:
                generated_name = generated_name.strip()
            if not generated_name:
                continue
            matches_requested_end = (
                end_letter is None or generated_name[-1] == end_letter
            )
            if matches_requested_end and generated_name not in generated_names:
                generated_names.append(generated_name)
                if len(generated_names) == how_many:
                    return generated_names

        raise RuntimeError(
            f"Generated {len(generated_names)} of {how_many} requested strings "
            f"within {attempt_budget} attempts"
        )
