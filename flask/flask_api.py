"""Local text demo and JSON endpoint for Naamkaran."""

from pathlib import Path

from flask import Flask, jsonify, render_template, request
from naamkaran import generate_names

app = Flask(__name__, template_folder=str(Path(__file__).parent / "templates"))


def generate(data):
    """Apply the same limits to the browser and the API."""
    if not isinstance(data, dict):
        raise ValueError("Supply a JSON object.")
    model = data.get("model")
    if model not in (None, "india", "florida"):
        raise ValueError("Choose india or florida.")
    try:
        count = int(data.get("how_many", 1))
        length = int(data.get("max_length", 28 if model else 5))
        temperature = float(data.get("temperature", 1.0 if model else 0.5))
    except (ValueError, TypeError, OverflowError) as exc:
        raise ValueError("Invalid count, length, or temperature.") from exc
    if not 1 <= count <= 100:
        raise ValueError("Choose between 1 and 100 names.")
    if not 1 <= length <= 28:
        raise ValueError("Choose a maximum length between 1 and 28.")
    if not 0.1 <= temperature <= 2.0:
        raise ValueError("Choose a temperature between 0.1 and 2.")
    label = data.get("gender", None if model else "M")
    if label not in ("F", "M", None):
        raise ValueError("Use F, M, or null for gender.")
    return generate_names(
        model=model,
        start_letter=data.get("start_letter", None if model else "A"),
        end_letter=data.get("end_letter") or None,
        how_many=count,
        max_length=length,
        gender=label,
        temperature=temperature,
        max_attempts=max(1000, count * 100),
    )


@app.route("/", methods=["GET", "POST"])
def index():
    """Present the demo without third-party scripts or remote assets."""
    fields = request.form.to_dict()
    names = []
    error = None
    if request.method == "POST":
        try:
            choice = fields.get("source", "")
            named = choice in ("india", "florida")
            names = generate(
                {
                    **fields,
                    "model": choice if named else None,
                    "gender": None if named else choice or None,
                    "start_letter": fields.get("start_letter") or None,
                }
            )
        except FileNotFoundError:
            error = "The requested model is unavailable. Check the model directory."
        except (ValueError, RuntimeError) as exc:
            error = str(exc)
    return render_template("index.html", fields=fields, names=names, error=error)


@app.post("/generate_names")
def generate_names_api():
    """Return the generated names as a JSON array under the names key."""
    try:
        return jsonify(names=generate(request.get_json(silent=True)))
    except FileNotFoundError:
        return jsonify(error="The requested model is unavailable."), 503
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except RuntimeError:
        return jsonify(error="Could not produce enough matching names."), 422


if __name__ == "__main__":
    app.run(debug=False)
