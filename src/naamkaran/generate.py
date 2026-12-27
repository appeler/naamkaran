"""Command-line entry point for generating names."""

from __future__ import annotations

import os
import sys
from typing import TYPE_CHECKING

from ._resources import MODEL_DIR_ENV, MODEL_MANIFEST
from .naam import Naamkaran
from .utils import get_args

if TYPE_CHECKING:
    from pathlib import Path


class GenerateNames(Naamkaran):
    """Generate synthetic name-like strings from local or published weights."""

    MODEL_FN = "models/naamkaran.pt"
    VOCAB_FN = "models/vocabulary.parquet"

    @staticmethod
    def generate(
        start_letter: str | None = None,
        end_letter: str | None = None,
        how_many: int = 1,
        max_length: int | None = None,
        gender: str | None = "auto",
        temperature: float | None = None,
        model_fn: str = "",
        vocab_fn: str = "",
        max_attempts: int | None = None,
        *,
        model: str | None = None,
        model_dir: str | Path | None = None,
    ) -> list[str]:
        """Sample names from a published or local checkpoint.

        Choose model="india" or model="florida" for a spelling model. Omit
        start_letter to sample the first character too. Omit model to use
        the original conditional model or a local training directory.
        The automatic label is M for the original and absent for named models.
        """
        if gender == "auto":
            gender = None if model is not None else "M"
        if model is not None:
            options = MODEL_MANIFEST["models"]
            if not isinstance(model, str) or model not in options:
                raise ValueError("model must be 'india' or 'florida'")
            if gender is not None:
                raise ValueError("Spelling models take no gender. Omit gender.")
            if model_fn or vocab_fn:
                raise ValueError("Choose a named model or custom filenames")
            model_fn = options[model]["weights"]
            vocab_fn = options[model]["vocabulary"]

        if max_length is None:
            max_length = 28 if gender is None else 5
        if temperature is None:
            temperature = 1.0 if gender is None else 0.5
        return Naamkaran.generate(
            start_letter,
            end_letter,
            how_many,
            max_length,
            gender,
            temperature,
            model_fn or GenerateNames.MODEL_FN,
            vocab_fn or GenerateNames.VOCAB_FN,
            max_attempts,
            model_dir=model_dir,
        )


generate_names = GenerateNames.generate


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface and print one generated string per line."""
    args = get_args(
        sys.argv[1:] if argv is None else argv,
        "Naamkaran",
        "Generate synthetic name-like strings from local or published weights.",
        "Happy naming!",
    )
    try:
        if (
            args.gender == "none"
            and args.model is None
            and args.model_dir is None
            and MODEL_DIR_ENV not in os.environ
        ):
            raise ValueError("Select a spelling model with --model or --model-dir")
        start = args.start_letter
        gender = args.gender
        if args.model is None:
            if start is None and gender != "none":
                start = "a"
            if gender is None:
                gender = "M"
        names = generate_names(
            start,
            args.end_letter,
            args.how_many,
            args.max_length,
            None if gender == "none" else gender,
            args.temperature,
            max_attempts=args.max_attempts,
            model=args.model,
            model_dir=args.model_dir,
        )
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        sys.stderr.write(f"generate_names: {exc}\n")
        return 2
    sys.stdout.write("\n".join(names) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
