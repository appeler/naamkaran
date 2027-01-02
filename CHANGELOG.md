# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.5.0] - 2027-01-02

- Require Python 3.14 or later. Python 3.13 users can stay on 0.4.0.

## [0.4.0]

### Fixed

- Split distinct cleaned spellings into training, validation and test sets.
  The old notebook reused training rows in both evaluation sets. Its scores
  do not establish performance on unseen spellings.
- Score every test row, exclude padding and report the probability of each
  complete spelling. Newly trained models learn a distinct end symbol.
- Require both local files. Missing files previously fell back to the
  published model, which could pair local weights with the wrong vocabulary.

### Added

- Select the India or Florida spelling model with `model="india"` or
  `model="florida"` in Python, or `--model india` and `--model florida`
  in the CLI. Both load SafeTensors from the pinned Hub release, can sample
  the first letter and take no gender label.
- Train from first names alone, including aggregated tables. Use `model_dir`
  in Python or `--model-dir` on the command line to choose a local run.
  For spelling-only models, use `gender=None` or `--gender none`.

### Changed

- The local text demo and JSON API now share Flask. Run
  `uv run --extra web python flask/flask_api.py` in a source checkout.
  The web extra no longer installs Gradio, Pillow or orjson.
- The original checkpoint is unchanged. All 48 seeded generation calls
  matched 0.3.0 exactly on CPU with PyTorch 2.15. Only new checkpoints
  preserve internal spaces and learn stopping from training targets.

## [0.3.0] - 2026-08-17

### Changed

- Store model weights and the typed Parquet vocabulary on Hugging Face at an
  immutable revision instead of shipping weights and a version-sensitive
  scikit-learn pickle in the wheel.
- Verify downloaded artifact hashes against a packaged model manifest.
- Adopt the py-canon project structure, uv_build backend, quality checks, and
  reusable release workflows.
- Move the import package to the standard `src` layout.
- Bound rejection sampling and validate generation controls so impossible
  requests fail instead of hanging indefinitely.

### Fixed

- Treat both reserved model output indices as stop tokens instead of indexing
  past the end of the vocabulary.
- Make the console command print generated strings and exit successfully.

## [0.2.0]

- Generative LSTM model for names, trained on Florida Voter Registration
  Data, with a CLI and optional Flask/Gradio web front ends.
