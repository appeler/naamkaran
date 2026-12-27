"""Validation and token-boundary contracts for name generation."""

from __future__ import annotations

from unittest.mock import patch

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
import torch

from naamkaran import generate_names
from naamkaran.model import NameGenerator
from naamkaran.naam import Naamkaran


@pytest.mark.parametrize(
    "overrides",
    [
        {"start_letter": ""},
        {"start_letter": "ab"},
        {"end_letter": "ab"},
        {"how_many": 0},
        {"how_many": True},
        {"max_length": 0},
        {"gender": "X"},
        {"temperature": 0},
        {"temperature": True},
        {"temperature": float("inf")},
        {"max_attempts": 0},
    ],
)
def test_invalid_generation_controls_fail_before_loading_models(
    overrides: dict[str, object],
) -> None:
    """Invalid requests fail deterministically without touching model assets."""
    arguments = {
        "start_letter": "a",
        "end_letter": None,
        "how_many": 1,
        "max_length": 5,
        "gender": "F",
        "temperature": 0.5,
        "max_attempts": None,
        **overrides,
    }
    with pytest.raises(ValueError, match="must be"):
        Naamkaran._validate_request(**arguments)


def test_default_attempt_budget_scales_with_requested_count() -> None:
    """The rejection-sampling budget is explicit and proportional."""
    budget = Naamkaran._validate_request("a", None, 3, 5, "F", 0.5, None)
    assert budget == 3 * Naamkaran.ATTEMPTS_PER_REQUESTED_NAME


def test_every_non_vocabulary_model_index_is_a_stop_token() -> None:
    """Both reserved model outputs stop generation instead of indexing past tokens."""
    vocabulary_size = 55
    assert not Naamkaran._is_stop_token(0, vocabulary_size)
    assert Naamkaran._is_stop_token(55, vocabulary_size)
    assert Naamkaran._is_stop_token(56, vocabulary_size)
    assert not Naamkaran._is_stop_token(54, vocabulary_size)


def test_space_is_a_delimiter_only_for_original_weights(tmp_path):
    pq.write_table(
        pa.table({"token": [" ", "A", "b"]}), tmp_path / "vocabulary.parquet"
    )
    for extra, expected in [(2, "A"), (1, "A b")]:
        model = NameGenerator(3 + extra, 2, 8, 3 + extra)
        torch.save(model.state_dict(), tmp_path / "naamkaran.pt")
        with patch(
            "torch.multinomial", side_effect=[torch.tensor([i]) for i in (0, 2, 3)]
        ):
            assert generate_names("A", model_dir=tmp_path) == [expected]


@pytest.mark.parametrize("key", ["india", "florida"])
def test_named_model_samples_initial_and_learns_stop(tmp_path, key):
    from safetensors.torch import save_file

    folder = tmp_path / key
    folder.mkdir()
    pq.write_table(pa.table({"token": [" ", "A", "b"]}), folder / "vocabulary.parquet")
    model = NameGenerator(4, 1, 8, 4)
    save_file(model.state_dict(), folder / "model.safetensors")
    draws = [torch.tensor([i]) for i in (1, 0, 2, 3)]
    with patch("torch.multinomial", side_effect=draws):
        assert generate_names(model=key, model_dir=tmp_path) == ["A b"]
    with pytest.raises(ValueError, match="Omit gender"):
        generate_names(model=key, gender="F")
    with pytest.raises(ValueError, match="custom filenames"):
        generate_names(model=key, model_fn="other.pt")


def test_unknown_model_fails_without_network():
    with pytest.raises(ValueError, match="model must"):
        generate_names(model="unknown")


def test_spelling_truncation_never_counts_trailing_spaces_as_new_names(tmp_path):
    pq.write_table(
        pa.table({"token": [" ", "A", "b"]}), tmp_path / "vocabulary.parquet"
    )
    model = NameGenerator(4, 1, 8, 4)
    torch.save(model.state_dict(), tmp_path / "naamkaran.pt")
    with patch("torch.multinomial", side_effect=[torch.tensor([i]) for i in (2, 0)]):
        assert generate_names("A", gender=None, model_dir=tmp_path, max_length=3) == [
            "Ab"
        ]
    with pytest.raises(ValueError, match="whitespace"):
        generate_names("A", gender=None, model_dir=tmp_path, end_letter=" ")
