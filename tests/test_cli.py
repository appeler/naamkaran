"""Command-line interface contracts."""

from unittest.mock import patch

from naamkaran.generate import main


def test_main_prints_names_and_returns_success(capsys) -> None:
    """The installed console script writes output and returns a zero status."""
    with patch("naamkaran.generate.generate_names", return_value=["Ari", "Avi"]):
        status = main(["--start_letter", "A", "--how_many", "2"])

    assert status == 0
    assert capsys.readouterr().out == "Ari\nAvi\n"


def test_cli_selects_local_spelling_checkpoint(capsys):
    with patch("naamkaran.generate.generate_names", return_value=["Nila"]) as draw:
        assert main(["--model-dir", "rolls", "--gender", "none", "-s", "N"]) == 0
    assert draw.call_args.kwargs["model_dir"] == "rolls"
    assert draw.call_args.args[4] is None
    assert capsys.readouterr().out == "Nila\n"


def test_missing_local_directory_is_an_error(tmp_path, capsys):
    assert main(["--model-dir", str(tmp_path)]) == 2
    captured = capsys.readouterr()
    assert "Missing local model file" in captured.err
    assert not captured.out


def test_cli_supports_unconstrained_indian_names(capsys):
    with patch("naamkaran.generate.generate_names", return_value=["Vina"]) as draw:
        assert main(["--model", "india"]) == 0
    assert draw.call_args.kwargs["model"] == "india"
    assert draw.call_args.args[0] is None
    assert draw.call_args.args[4] is None
    assert capsys.readouterr().out == "Vina\n"
