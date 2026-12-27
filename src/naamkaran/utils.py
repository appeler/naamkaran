"""To process arguments from the command line."""

import argparse


def get_args(
    argv: list[str], prog: str, description: str, epilog: str
) -> argparse.Namespace:
    """Returns arguments from the command line."""
    parser = argparse.ArgumentParser(
        prog=prog,
        description=description,
        epilog=epilog,
    )
    parser.add_argument(
        "-s",
        "--start_letter",
        type=str,
        default=None,
        help="Starting letter. Defaults to a for the "
        "original model. Spelling models sample it.",
    )
    parser.add_argument(
        "-e",
        "--end_letter",
        type=str,
        default=None,
        help="The ending letter of the name.",
    )
    parser.add_argument(
        "-n",
        "--how_many",
        type=int,
        default=1,
        help="Number of names to generate (default 1).",
    )
    parser.add_argument(
        "-m",
        "--max_length",
        type=int,
        default=None,
        help="Maximum length. Defaults to 5 for the "
        "original model and 28 for spelling models.",
    )
    parser.add_argument(
        "-g",
        "--gender",
        type=str,
        default=None,
        choices=["F", "M", "none"],
        help="Defaults to M for the original model. "
        "Use none for a local spelling model.",
    )
    parser.add_argument(
        "--model",
        choices=["india", "florida"],
        help="Select an unconditioned spelling model.",
    )
    parser.add_argument(
        "--model-dir",
        help="Local directory containing both the weights and vocabulary.",
    )
    parser.add_argument(
        "-t",
        "--temperature",
        type=float,
        default=None,
        help="Temperature. Defaults to 0.5 for the "
        "original model and 1 for spelling models.",
    )
    parser.add_argument(
        "--max_attempts",
        type=int,
        default=None,
        help="Maximum attempts. Defaults to 1,000 per requested name.",
    )

    return parser.parse_args(argv)
