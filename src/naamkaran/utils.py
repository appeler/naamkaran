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
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "-s",
        "--start_letter",
        type=str,
        default=None,
        help="The starting letter of the name.",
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
        help="How many names to generate.",
    )
    parser.add_argument(
        "-m",
        "--max_length",
        type=int,
        default=None,
        help="Maximum length of the name.",
    )
    parser.add_argument(
        "-g",
        "--gender",
        type=str,
        default=None,
        choices=["F", "M", "none"],
        help="Model label. Use none for spelling-only models.",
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
        help="Temperature for the softmax function.",
    )
    parser.add_argument(
        "--max_attempts",
        type=int,
        default=None,
        help="Maximum candidates to sample before failing.",
    )

    return parser.parse_args(argv)
