"""TerraLens Flask application."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from PIL import Image, UnidentifiedImageError

from terralens import TerraLensService

ROOT = Path(__file__).resolve().parent
ARTIFACT_PATH = Path(os.getenv("TERRALENS_ARTIFACT", ROOT / "artifacts" / "terralens.joblib"))

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
service = TerraLensService(ARTIFACT_PATH, ROOT / "static" / "demo") if ARTIFACT_PATH.exists() else None


def read_image(field: str) -> Image.Image:
    upload = request.files.get(field)
    if upload is None or not upload.filename:
        raise ValueError(f"Missing {field} image")
    try:
        image = Image.open(upload.stream)
        image.load()
        return image.convert("RGB")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError(f"{field.title()} must be a valid image") from exc


@app.get("/")
def index():
    demos = sorted(path.name for path in (ROOT / "static" / "demo").glob("*.jpg"))
    return render_template("index.html", ready=service is not None, demos=demos[:20])


@app.get("/api/health")
def health():
    return jsonify({"ready": service is not None, "model": "TerraLens RGB classifier"})


@app.get("/api/model-card")
def model_card():
    if service is None:
        return jsonify({"error": "Model artifact not found. Run scripts/train_model.py."}), 503
    return jsonify(service.metrics)


@app.post("/api/analyze")
def analyze():
    if service is None:
        return jsonify({"error": "Model is not ready. Run the training script first."}), 503
    try:
        return jsonify(service.analyze(read_image("image")))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.post("/api/compare")
def compare():
    if service is None:
        return jsonify({"error": "Model is not ready. Run the training script first."}), 503
    try:
        return jsonify(service.compare(read_image("before"), read_image("after")))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@app.errorhandler(413)
def too_large(_error):
    return jsonify({"error": "Image is too large. Maximum upload size is 8 MB."}), 413


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.getenv("PORT", "5000")), debug=os.getenv("FLASK_DEBUG") == "1")

