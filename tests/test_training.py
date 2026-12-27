"""Regression tests for splitting, likelihood, and the decoder."""

import math
import string
from unittest.mock import patch

import pyarrow.parquet as pq
import pytest
import torch

from naamkaran import generate_names
from training.evaluate import evaluate, score
from training.prepare import SPLITS, prepare
from training.train import BOUNDARY, INDEX, PAD, batches, encode, epoch_loss, train


def make_source(tmp_path):
    source = tmp_path / "names.csv"
    rows = [f"A{letter},F" for letter in string.ascii_lowercase]
    rows.extend(["  AA  ,M", "a1a,F", "J,E", "No,U", "X,F", "J-J,M", "A B,M"])
    source.write_text("name_first,gender\n" + "\n".join(rows))
    return source


def test_disjoint_cleaned_spellings_and_conflicts(tmp_path):
    info = prepare(make_source(tmp_path), tmp_path)
    assert info["conflicting_labels"] == 1
    assert info["sizes"] == {"train": 22, "validation": 3, "test": 3}
    records = [
        row
        for key in SPLITS
        for row in pq.read_table(tmp_path / f"{key}.parquet").to_pylist()
    ]
    assert len({r["name_first"].casefold() for r in records}) == len(records) == 28
    assert {"name_first": "Aa", "gender": "F"} in records
    assert {"name_first": "A B", "gender": "M"} in records


def test_start_end_and_padding_are_distinct_from_characters():
    data = encode(["Jo", "Jo B"], ["F", "M"])
    x, g, y = next(batches(data, 3, "cpu"))
    assert g.tolist() == [0, 1]
    assert x[0, :3].tolist() == [BOUNDARY, INDEX["J"], INDEX["o"]]
    assert y[0].tolist() == [INDEX["J"], INDEX["o"], BOUNDARY, PAD, PAD]
    assert y[1, 2] == INDEX[" "] == 0
    assert y[1, -1] == BOUNDARY


class Uniform(torch.nn.Module):
    def forward(self, x, gender, hidden):
        return torch.zeros((*x.shape, BOUNDARY + 1)), None


def test_likelihood_includes_start_and_end_excludes_padding_and_keeps_partial():
    data = encode(["Jo", "Ali", "A Bc"], [None] * 3)
    for batch_size in (1, 2, 3):
        result = score(Uniform(), data, batch_size)
        assert result["names"] == 3
        assert result["symbols_including_end"] == 12
        assert result["continuation_characters"] == 6
        assert result["correct_characters"] == 1  # only the space
        assert result["perplexity"] == pytest.approx(BOUNDARY + 1)
        assert result["nats_per_name"] == pytest.approx(4 * math.log(BOUNDARY + 1))
        loss = epoch_loss(Uniform(), data, batch_size, "cpu")
        assert loss == pytest.approx(result["nats_per_symbol"])


def test_continuations_require_correct_stop_and_ignore_padded_positions():
    data = encode(["Jo", "Jane"], [None, None])
    _, _, y = next(batches(data, 2, "cpu"))
    logits = torch.zeros(2, y.size(1), BOUNDARY + 1)
    logits.scatter_(2, y.clamp_min(0).unsqueeze(-1), 1)
    logits[1, -1, INDEX["x"]] = 2
    with patch.object(Uniform, "forward", return_value=(logits, None)):
        result = score(Uniform(), data)
    assert result["next_character_accuracy"] == 1
    assert result["exact_continuation_accuracy"] == 0.5


@pytest.mark.parametrize("spelling_only", [False, True])
def test_checkpoint_round_trip(tmp_path, monkeypatch, spelling_only):
    source = make_source(tmp_path)
    if spelling_only:
        source.write_text(
            "name_first\n" + "\n".join("A" + c for c in string.ascii_lowercase)
        )
    prepare(source, tmp_path, spelling_only=spelling_only)
    output = tmp_path / "model"
    history = train(tmp_path, output, epochs=2, batch_size=7)
    (output / "history.json").unlink()
    assert train(tmp_path, output, epochs=2, batch_size=7) == history
    result = evaluate(tmp_path, output, batch_size=2)
    assert result["selected"] == min(history, key=lambda r: r["validation"])
    assert result["test"]["names"] == 3
    monkeypatch.setenv("NAAMKARAN_MODEL_DIR", str(output))
    gender = None if spelling_only else "F"
    draws = [torch.tensor([index]) for index in (0, INDEX["B"], BOUNDARY)]
    with patch("torch.multinomial", side_effect=draws):
        assert generate_names("A", gender=gender) == ["A B"]
    with pytest.raises(ValueError, match="gender"):
        generate_names("A", gender="F" if spelling_only else None)


def test_aggregated_rolls_give_each_spelling_one_vote(tmp_path):
    source = tmp_path / "rolls.csv"
    rows = [f"A{letter},20" for letter in string.ascii_lowercase]
    rows.extend(["Aa,1000", "AA,30", "Q,123"])
    source.write_text("first_name,count\n" + "\n".join(rows))
    result = prepare(source, tmp_path, spelling_only=True, name_column="first_name")
    assert result["rows"] == 29
    assert result["spellings"] == 26
    assert result["conflicting_labels"] is None
