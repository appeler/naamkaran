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
It was trained on names from early 2022 Florida voter registration data.

Use the outputs for demonstrations, testing, and exploratory applications. They
are not verified personal names or representative population samples. The model
can reproduce spelling patterns, imbalance, errors, and social biases in the
training data. Its binary gender conditioning does not represent the full range
of gender identities. Do not use its outputs to infer identity, ethnicity,
citizenship, eligibility, or another sensitive attribute.

Gradio App.
------------
`Naamkaran on HF <https://huggingface.co/spaces/sixtyfold/generate_names>`__

Installation
------------

Naamkaran can be installed from PyPI using pip:

.. code-block:: bash

    pip install naamkaran

For development with all tools:

.. code-block:: bash

    uv sync --all-groups --all-extras

For web applications (Gradio/Flask):

.. code-block:: bash

    pip install "naamkaran[web]"

General API
-----------

The general API for naamkaran is as follows:

::

    # naamkaran is the package name
    from naamkaran.generate import generate_names

    # generate_names is the function that generates names

    positional arguments:
      start_letter  The letter to start the name with (default: "a")

    optional arguments:
        end_letter  The letter to end the name with (default: None)
        how_many    The number of names to generate (default: 1)
        max_length  The maximum length of the name (default: 5)
        gender      The gender of the name (default: "M")
        temperature The temperature of the model (default: 0.5)
        max_attempts Maximum candidates to sample before failing

    # generate 10 names starting with 'A'
    generate_names('A', how_many=10)
    ['Allis', 'Alber', 'Aderi', 'Albri', 'Alawa',
    'Arver', 'Agnee', 'Anous', 'Areyd', 'Adria']


    # generate 10 names starting with 'B' and ending with 'n'
    generate_names('B', end_letter='n', how_many=10)
    ['Brian', 'Beran', 'Burin', 'Bahan', 'Balin',
    'Bounn', 'Baran', 'Balan', 'Belin', 'Brion']

    # generate 5 names starting with 'B' and ending with 'n' with a maximum length of 4
    generate_names('B', end_letter='n', how_many=5, max_length=4)
    ['Bern', 'Bren', 'Bran', 'Bonn', 'Brun']

    # generate 10 names starting with 'D' and ending with 'd' with a maximum length of 6
    # and a temperature of 0.5
    generate_names('D', end_letter='d', how_many=5, max_length=6, temperature=0.5)
    ['Derayd', 'Davind', 'Deland', 'Denild', 'David']

    # generate 10 female names starting with 'A' and ending with 'e' with a maximum length of 5
    # and a temperature of 0.5
    generate_names('A', end_letter='e', how_many=10, max_length=5, gender="F", temperature=0.5)
    ['Annhe', 'Annie', 'Altre', 'Anne', 'Ashle',
    'Arine', 'Anice', 'Andre', 'Anale', 'Allie']


Data
----

The model is trained on names from the Florida Voter Registration Data from early 2022.
The data are available on the `Harvard Dataverse <http://dx.doi.org/10.7910/DVN/UBIG3F>`__

The trained model and vocabulary are published at
`gojiberries/naamkaran <https://huggingface.co/gojiberries/naamkaran>`__.
Naamkaran downloads the artifacts from an immutable Hugging Face commit on
first use and verifies their SHA-256 hashes against the packaged
``model_manifest.json``. Set ``NAAMKARAN_MODEL_DIR`` to use an explicitly
managed local copy. The Hugging Face client honors its standard authentication
configuration, including ``HF_TOKEN``.


Training and evaluation
-----------------------

Use a private CSV or CSV.gz with a ``name_first`` column. The following commands
train on spellings alone. To condition on the recorded label, supply a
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

To sample from a local spelling-only run, set ``NAAMKARAN_MODEL_DIR`` to the
run folder and pass ``gender=None`` to ``generate_names``. A space is a regular
character. Only newly trained checkpoints have a learned end symbol. The
published weights still rely on the length limit or sampling an unused index.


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
