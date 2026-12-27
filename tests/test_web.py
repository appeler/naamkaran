"""Check that the form and API handle the two conditioning modes consistently."""

import runpy
from pathlib import Path
from unittest.mock import patch

import pytest


@pytest.fixture
def client():
    path = Path(__file__).resolve().parents[1] / "flask" / "flask_api.py"
    with patch("naamkaran.generate_names", return_value=["Ari"]) as draw:
        yield runpy.run_path(str(path))["app"].test_client(), draw


def test_form_and_json_use_the_same_spelling_mode(client):
    client, draw = client
    assert client.get("/").status_code == 200
    response = client.post("/", data={"source": "india"})
    assert b"<li>Ari</li>" in response.data
    assert draw.call_args.kwargs["gender"] is None
    assert draw.call_args.kwargs["model"] == "india"
    response = client.post("/generate_names", json={"model": "india"})
    assert response.get_json() == {"names": ["Ari"]}
    assert draw.call_args.kwargs["gender"] is None
    assert draw.call_args.kwargs["model"] == "india"


def test_invalid_web_label_fails_before_sampling(client):
    client, _ = client
    response = client.post("/generate_names", json={"gender": ["M"]})
    assert response.status_code == 400
