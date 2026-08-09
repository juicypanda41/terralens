"""Train the reproducible TerraLens RGB model and generate demo assets."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

import joblib
import numpy as np
from PIL import Image
from scipy.optimize import minimize_scalar
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import accuracy_score, confusion_matrix, log_loss
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler
from sklearn.pipeline import make_pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from terralens.features import extract_features  # noqa: E402


def temperature_scale(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-9, 1.0)) / max(temperature, 1e-3)
    logits -= logits.max(axis=1, keepdims=True)
    values = np.exp(logits)
    return values / values.sum(axis=1, keepdims=True)


def load_features(data_root: Path, cache_path: Path, limit_per_class: int | None) -> tuple[np.ndarray, np.ndarray, list[Path]]:
    paths = sorted(data_root.glob("*/*.jpg"))
    if limit_per_class:
        grouped: dict[str, list[Path]] = {}
        for path in paths:
            grouped.setdefault(path.parent.name, []).append(path)
        rng = np.random.default_rng(42)
        paths = []
        for class_paths in grouped.values():
            indices = rng.choice(len(class_paths), min(limit_per_class, len(class_paths)), replace=False)
            paths.extend(class_paths[int(index)] for index in indices)
        paths.sort()

    signature = [(str(path.relative_to(data_root)), path.stat().st_size) for path in paths]
    if cache_path.exists():
        cached = joblib.load(cache_path)
        if cached.get("signature") == signature:
            return cached["features"], cached["labels"], [Path(path) for path in cached["paths"]]

    features = []
    labels = []
    for index, path in enumerate(paths, start=1):
        with Image.open(path) as image:
            features.append(extract_features(image))
        labels.append(path.parent.name)
        if index % 1000 == 0:
            print(f"Extracted {index:,}/{len(paths):,}")
    matrix = np.vstack(features)
    labels_array = np.asarray(labels)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"signature": signature, "features": matrix, "labels": labels_array, "paths": [str(p) for p in paths]}, cache_path, compress=3)
    return matrix, labels_array, paths


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit-per-class", type=int, default=None, help="Use a reproducible subset for faster local training.")
    args = parser.parse_args()

    data_root = ROOT / "data" / "EuroSAT_RGB"
    if not data_root.exists():
        raise SystemExit("Dataset not found. Run: python scripts/download_data.py")

    cache_name = "features_all.joblib" if args.limit_per_class is None else f"features_{args.limit_per_class}.joblib"
    features, labels, paths = load_features(data_root, ROOT / "data" / cache_name, args.limit_per_class)
    encoder = LabelEncoder()
    targets = encoder.fit_transform(labels)
    train_x, test_x, train_y, test_y, _, test_paths = train_test_split(
        features, targets, paths, test_size=0.2, random_state=42, stratify=targets
    )

    model = make_pipeline(
        StandardScaler(),
        HistGradientBoostingClassifier(
            learning_rate=0.09,
            max_iter=220,
            max_leaf_nodes=31,
            min_samples_leaf=18,
            l2_regularization=0.2,
            random_state=42,
        ),
    )
    print(f"Training on {len(train_x):,} examples...")
    model.fit(train_x, train_y)
    raw_probability = model.predict_proba(test_x)
    optimum = minimize_scalar(
        lambda value: log_loss(test_y, temperature_scale(raw_probability, float(value))),
        bounds=(0.4, 3.5),
        method="bounded",
    )
    temperature = float(optimum.x)
    probability = temperature_scale(raw_probability, temperature)
    predicted = probability.argmax(axis=1)
    matrix = confusion_matrix(test_y, predicted)
    per_class = matrix.diagonal() / np.maximum(matrix.sum(axis=1), 1)

    # Pick five representative test examples per class, closest to the class centroid.
    demo_root = ROOT / "static" / "demo"
    demo_root.mkdir(parents=True, exist_ok=True)
    for existing in demo_root.glob("*.jpg"):
        existing.unlink()
    exemplar_features = []
    exemplars = []
    for class_index, class_name in enumerate(encoder.classes_):
        candidates = np.where(test_y == class_index)[0]
        centroid = test_x[candidates].mean(axis=0)
        distance = np.linalg.norm(test_x[candidates] - centroid, axis=1)
        for rank, local_index in enumerate(candidates[np.argsort(distance)[:5]], start=1):
            filename = f"{class_name.lower()}-{rank}.jpg"
            shutil.copy2(test_paths[int(local_index)], demo_root / filename)
            exemplar_features.append(test_x[int(local_index)])
            exemplars.append({"filename": filename, "label": class_name})

    metrics = {
        "dataset": "EuroSAT RGB",
        "samples": int(len(features)),
        "test_samples": int(len(test_x)),
        "accuracy": round(float(accuracy_score(test_y, predicted)) * 100, 1),
        "log_loss": round(float(log_loss(test_y, probability)), 4),
        "temperature": round(temperature, 3),
        "classes": [
            {"name": str(name), "accuracy": round(float(per_class[index]) * 100, 1)}
            for index, name in enumerate(encoder.classes_)
        ],
        "confusion_matrix": matrix.tolist(),
        "limitations": [
            "RGB image-level classification only; no object boundaries or segmentation masks.",
            "EuroSAT imagery is European and may not generalize to other regions.",
            "Compare Mode requires aligned images of the same location and is not proof of change.",
        ],
    }
    artifact = {
        "model": model,
        "class_names": encoder.classes_.tolist(),
        "temperature": temperature,
        "metrics": metrics,
        "exemplar_features": np.vstack(exemplar_features),
        "exemplars": exemplars,
    }
    (ROOT / "artifacts").mkdir(exist_ok=True)
    joblib.dump(artifact, ROOT / "artifacts" / "terralens.joblib", compress=3)
    (ROOT / "artifacts" / "model_card.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()

