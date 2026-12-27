"""Build disjoint training, validation and test sets by cleaned spelling."""

import argparse
import hashlib
import json
import re
from pathlib import Path

import pyarrow as pa
import pyarrow.csv as csv
import pyarrow.parquet as pq
from sklearn.model_selection import train_test_split

UNSUPPORTED = re.compile("[^a-zA-Z' -]")
SPLITS = ("train", "validation", "test")
SEED = 42


def clean(raw: str) -> str:
    """Canonicalize after removing unsupported characters so case variants agree."""
    return UNSUPPORTED.sub("", raw).strip().title()


def split(names: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Shuffle once for training, then split only the reserved rows."""
    train, remainder = train_test_split(names, test_size=0.2, random_state=SEED)
    validation, test = train_test_split(remainder, test_size=0.5, random_state=SEED)
    return train, validation, test


def prepare(
    source: Path,
    folder: Path,
    *,
    spelling_only: bool = False,
    name_column: str = "name_first",
) -> dict:
    """Keep one row per spelling, recording conflicts before keeping the first label."""
    columns = [name_column] if spelling_only else [name_column, "gender"]
    data = csv.open_csv(
        source,
        convert_options=csv.ConvertOptions(
            include_columns=columns, column_types=dict.fromkeys(columns, pa.string())
        ),
    )
    # Preserve the order of first occurrence across chunks without loading voter rows.
    originals = {}
    rows = 0
    for batch in data:
        rows += len(batch)
        originals.update(dict.fromkeys(zip(*batch.to_pydict().values(), strict=True)))

    labels = {}
    conflicts = set()
    for row in originals:
        if not spelling_only and row[1] not in {"F", "M"}:
            continue
        name = clean(row[0])
        if len(name) < 2 or not any(c.isalpha() for c in name):
            continue
        label = None if spelling_only else row[1]
        if labels.setdefault(name, label) != label:
            conflicts.add(name)

    parts = split(list(labels))
    if set().union(*parts) != labels.keys() or sum(map(len, parts)) != len(labels):
        raise ValueError("Each distinct spelling must occur exactly once")
    folder.mkdir(parents=True, exist_ok=True)
    for key, part in zip(SPLITS, parts, strict=True):
        table = pa.table({"name_first": part, "gender": [labels[n] for n in part]})
        pq.write_table(table, folder / f"{key}.parquet")
    with source.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    info = {
        "source_sha256": digest,
        "rows": rows,
        "spellings": len(labels),
        "spelling_only": spelling_only,
        "conflicting_labels": None if spelling_only else len(conflicts),
        "split_seed": SEED,
        "sizes": dict(zip(SPLITS, map(len, parts), strict=True)),
    }
    (folder / "split.json").write_text(json.dumps(info, indent=2) + "\n")
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--spelling-only", action="store_true")
    parser.add_argument("--name-column", default="name_first")
    args = parser.parse_args()
    result = prepare(
        args.source,
        args.folder,
        spelling_only=args.spelling_only,
        name_column=args.name_column,
    )
    print(json.dumps(result, indent=2))  # noqa: T201
