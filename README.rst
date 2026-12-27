naamkaran: a generative model for names
---------------------------------------

.. image:: https://github.com/appeler/naamkaran/actions/workflows/ci.yml/badge.svg
    :target: https://github.com/appeler/naamkaran/actions/workflows/ci.yml
.. image:: https://img.shields.io/pypi/v/naamkaran.svg
    :target: https://pypi.python.org/pypi/naamkaran
.. image:: https://static.pepy.tech/badge/naamkaran
    :target: https://pepy.tech/projects/naamkaran
.. image:: https://img.shields.io/badge/docs-github.io-blue
    :target: https://appeler.github.io/naamkaran/
.. image:: https://img.shields.io/badge/%F0%9F%A4%97-models-yellow
    :target: https://huggingface.co/gojiberries/naamkaran

Naamkaran is a character-level LSTM that generates synthetic name-like strings.
The published model was trained on names from early 2022 Florida voter registration data.

Use the outputs for demonstrations, testing, and exploratory applications. They
are not verified personal names or representative population samples. The model
can reproduce spelling patterns, imbalance, errors, and social biases in the
training data. Its binary gender conditioning does not represent the full range
of gender identities. Do not use its outputs to infer identity, ethnicity,
citizenship, eligibility, or another sensitive attribute.

Installation
------------

.. code-block:: bash

    pip install naamkaran

Generate names
--------------

.. code-block:: python

    import torch
    from naamkaran import generate_names

    torch.manual_seed(42)
    print(generate_names("A", how_many=5, gender="F"))

On CPU with PyTorch 2.15 this produced
``['Astar', 'Argen', 'Adiel', 'Andre', 'Aliss']``.
Sampling can differ across platforms and PyTorch versions.

The published Florida model takes a starting letter and a recorded label
(``"M"`` by default or ``"F"``). It stops at the first space or the length
limit. Set ``end_letter`` to require a particular ending. The sampler returns
distinct strings and raises ``RuntimeError`` if it exhausts ``max_attempts``.
Higher temperatures allow more varied spellings.

.. code-block:: bash

    generate_names -s A -g F -n 5
    generate_names --help

Local models
------------

Pass a directory containing both ``naamkaran.pt`` and ``vocabulary.parquet``.
The directory takes precedence over ``NAAMKARAN_MODEL_DIR``. Missing files
raise an error. Use ``gender=None`` for a model trained on spellings alone.
For example, after training with the commands below, run

.. code-block:: python

    from naamkaran import generate_names

    print(generate_names("A", how_many=5, max_length=16, temperature=1,
                         gender=None, model_dir="training/runs/spellings"))

.. code-block:: bash

    generate_names --model-dir training/runs/spellings --gender none -s A -n 5 -m 16 -t 1

Local web demo
--------------

From a source checkout, run the following command and open
``http://127.0.0.1:5000/``. The same server accepts JSON requests at
``POST /generate_names``. For a spelling-only run, set ``NAAMKARAN_MODEL_DIR``
before starting the server and select None in the form or send ``"gender": null``.

.. code-block:: bash

    uv run --extra web python flask/flask_api.py

This local demo is separate from the `hosted demo <https://huggingface.co/spaces/sixtyfold/generate_names>`__.


Data
----

The `Florida voter registration data <https://doi.org/10.7910/DVN/UBIG3F>`__
require approved access. The package contains no voter records.

The trained model and vocabulary are published at
`gojiberries/naamkaran <https://huggingface.co/gojiberries/naamkaran>`__.
Naamkaran downloads the artifacts from an immutable Hugging Face commit on
first use and verifies their SHA-256 hashes against the packaged
``model_manifest.json``. Set ``NAAMKARAN_MODEL_DIR`` to use an explicitly
managed local copy. The Hugging Face client honors its standard authentication
configuration, including ``HF_TOKEN``.


Training and evaluation
-----------------------

From a source checkout, use a private CSV or CSV.gz with a ``name_first`` column. Use ``--name-column first_name`` if the column is named ``first_name``.
The following commands train on spellings alone. To condition on the recorded label, supply a
``gender`` column and omit ``--spelling-only``. The conditional run keeps the first F or M
record for each cleaned spelling. The preparation step reports how many
spellings had both labels.

.. code-block:: bash

    run=training/runs/spellings
    uv run --group train python -m training.prepare names.csv.gz "$run/splits" --spelling-only
    uv run --group train python -m training.train "$run/splits" "$run"
    uv run --group train python -m training.evaluate "$run/splits" "$run"

Use ``--device mps`` on Apple silicon or ``--device cuda`` on an NVIDIA GPU
for the training step. The training command resumes from the last complete
epoch in the run folder. Use a new folder when changing the input or settings.
Keep the splits and checkpoints private. The two notebooks call the same
functions.

Each distinct spelling receives equal weight. Training uses 80% of spellings.
Validation and testing each use half the remainder. Validation loss selects the
checkpoint. Test likelihood includes the first character and the end of the
name. Perplexity is the exponential of the average negative log probability
per symbol. Lower values mean the model assigned more probability to the
observed spellings. Next-character accuracy uses each true prefix and excludes
the first character, the end symbol and padding. An exact continuation also
requires stopping in the right place.

New checkpoints learn when to stop and can generate spaces within a name.
The published Florida weights predate this training procedure. Their original
validation and test sets overlapped training. The original notebook scores
cannot establish how well that model predicts unseen spellings.


Authors
-------

Rajashekar Chintalapati and Gaurav Sood

Contributing
------------

Contributions are welcome. Please open an issue if you find a bug or have a feature request.

License
-------

The package is released under the `MIT License <https://opensource.org/licenses/MIT>`_.

Related repositories
--------------------

`Related appeler projects <https://github.com/appeler/naamkaran/blob/main/RELATED.md>`__.
