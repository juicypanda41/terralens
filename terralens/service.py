"""Inference, explanations, retrieval, and comparison services."""

from __future__ import annotations

import base64
import io
import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from PIL import Image

from .features import extract_features, prepare_image

CLASS_DESCRIPTIONS = {
    "AnnualCrop": "Seasonal agricultural fields that are replanted each year.",
    "Forest": "Dense tree-covered land with a continuous vegetation canopy.",
    "HerbaceousVegetation": "Low-growing grasses and non-woody vegetation.",
    "Highway": "Major road corridors and their surrounding infrastructure.",
    "Industrial": "Large built structures associated with industrial activity.",
    "Pasture": "Open grassland primarily used for grazing.",
    "PermanentCrop": "Long-lived crops such as orchards and vineyards.",
    "Residential": "Dense built environments dominated by homes and streets.",
    "River": "Flowing inland water and adjacent riverbanks.",
    "SeaLake": "Large, relatively continuous bodies of water.",
}


def _data_url(image: Image.Image, fmt: str = "PNG") -> str:
    buffer = io.BytesIO()
    image.save(buffer, format=fmt)
    mime = "image/png" if fmt.upper() == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(buffer.getvalue()).decode('ascii')}"


def _temperature_scale(probabilities: np.ndarray, temperature: float) -> np.ndarray:
    logits = np.log(np.clip(probabilities, 1e-9, 1.0)) / max(temperature, 1e-3)
    logits -= logits.max(axis=1, keepdims=True)
    scaled = np.exp(logits)
    return scaled / scaled.sum(axis=1, keepdims=True)


class TerraLensService:
    def __init__(self, artifact_path: str | Path, demo_root: str | Path):
        artifact = joblib.load(artifact_path)
        self.model = artifact["model"]
        self.class_names = list(artifact["class_names"])
        self.temperature = float(artifact.get("temperature", 1.0))
        self.metrics = artifact.get("metrics", {})
        self.exemplar_features = np.asarray(artifact.get("exemplar_features", []), dtype=np.float32)
        self.exemplars = list(artifact.get("exemplars", []))
        self.demo_root = Path(demo_root)

    def _probabilities(self, feature: np.ndarray) -> np.ndarray:
        raw = self.model.predict_proba(feature.reshape(1, -1))
        return _temperature_scale(raw, self.temperature)[0]

    @staticmethod
    def _confidence_state(probabilities: np.ndarray) -> tuple[str, str, float]:
        peak = float(probabilities.max())
        entropy = float(-(probabilities * np.log(np.clip(probabilities, 1e-9, 1))).sum() / math.log(len(probabilities)))
        if peak >= 0.72 and entropy <= 0.62:
            return "Reliable match", "stable", entropy
        if peak >= 0.45:
            return "Ambiguous — compare alternatives", "caution", entropy
        return "Human review recommended", "review", entropy

    def _similar(self, feature: np.ndarray, limit: int = 3) -> list[dict[str, Any]]:
        if self.exemplar_features.size == 0:
            return []
        a = self.exemplar_features
        denominator = np.linalg.norm(a, axis=1) * max(float(np.linalg.norm(feature)), 1e-8)
        similarity = np.divide(a @ feature, denominator, out=np.zeros(len(a)), where=denominator > 0)
        result = []
        for index in np.argsort(similarity)[::-1][:limit]:
            item = dict(self.exemplars[int(index)])
            item["similarity"] = round(float(np.clip(similarity[index], 0, 1)) * 100, 1)
            item["url"] = f"/static/demo/{item['filename']}"
            result.append(item)
        return result

    def _occlusion_heatmap(self, image: Image.Image, class_index: int, base_probability: float) -> str:
        rgb = prepare_image(image)
        mean_color = rgb.mean(axis=(0, 1))
        grid = 8
        cell = 64 // grid
        importance = np.zeros((grid, grid), dtype=np.float32)
        for row in range(grid):
            for col in range(grid):
                occluded = rgb.copy()
                occluded[row * cell : (row + 1) * cell, col * cell : (col + 1) * cell] = mean_color
                candidate = Image.fromarray(np.uint8(np.clip(occluded * 255, 0, 255)))
                probability = self._probabilities(extract_features(candidate))[class_index]
                importance[row, col] = max(0.0, base_probability - float(probability))
        maximum = float(importance.max())
        if maximum > 0:
            importance /= maximum
        heat = np.kron(importance, np.ones((cell, cell), dtype=np.float32))
        overlay = np.zeros((64, 64, 4), dtype=np.uint8)
        overlay[:, :, 0] = 255
        overlay[:, :, 1] = np.uint8(165 * (1 - heat))
        overlay[:, :, 3] = np.uint8(175 * heat)
        base = Image.fromarray(np.uint8(rgb * 255)).convert("RGBA")
        composed = Image.alpha_composite(base, Image.fromarray(overlay, "RGBA"))
        resampling = getattr(Image, "Resampling", Image).NEAREST
        return _data_url(composed.resize((512, 512), resampling))

    def analyze(self, image: Image.Image, include_heatmap: bool = True) -> dict[str, Any]:
        feature = extract_features(image)
        probabilities = self._probabilities(feature)
        order = np.argsort(probabilities)[::-1]
        state, tone, entropy = self._confidence_state(probabilities)
        primary = int(order[0])
        predictions = [
            {
                "label": self.class_names[int(index)],
                "probability": round(float(probabilities[index]) * 100, 1),
                "description": CLASS_DESCRIPTIONS.get(self.class_names[int(index)], "Land-cover class."),
            }
            for index in order[:3]
        ]
        result: dict[str, Any] = {
            "predictions": predictions,
            "confidence_state": state,
            "confidence_tone": tone,
            "uncertainty": round(entropy * 100, 1),
            "similar": self._similar(feature),
            "disclaimer": "TerraLens provides screening evidence, not an official land-use determination.",
        }
        if include_heatmap:
            result["heatmap"] = self._occlusion_heatmap(image, primary, float(probabilities[primary]))
        return result

    def compare(self, before: Image.Image, after: Image.Image) -> dict[str, Any]:
        before_result = self.analyze(before, include_heatmap=False)
        after_result = self.analyze(after, include_heatmap=False)
        before_feature = extract_features(before)
        after_feature = extract_features(after)
        similarity = float(
            np.dot(before_feature, after_feature)
            / max(float(np.linalg.norm(before_feature) * np.linalg.norm(after_feature)), 1e-8)
        )
        semantic_change = float(np.clip((1.0 - similarity) * 240.0, 0.0, 100.0))
        changed_class = before_result["predictions"][0]["label"] != after_result["predictions"][0]["label"]
        if changed_class:
            semantic_change = min(100.0, semantic_change + 20.0)
        if semantic_change >= 65:
            status, tone = "Strong transition signal", "review"
        elif semantic_change >= 35:
            status, tone = "Possible change", "caution"
        else:
            status, tone = "Likely similar", "stable"

        before_array = prepare_image(before)
        after_array = prepare_image(after)
        difference = np.abs(before_array - after_array).mean(axis=2)
        difference = difference / max(float(np.quantile(difference, 0.95)), 1e-8)
        difference = np.clip(difference, 0, 1)
        overlay = np.zeros((64, 64, 4), dtype=np.uint8)
        overlay[:, :, 0] = 255
        overlay[:, :, 1] = 93
        overlay[:, :, 3] = np.uint8(190 * difference)
        base = Image.fromarray(np.uint8(after_array * 255)).convert("RGBA")
        visual = Image.alpha_composite(base, Image.fromarray(overlay, "RGBA"))
        resampling = getattr(Image, "Resampling", Image).NEAREST

        return {
            "before": before_result,
            "after": after_result,
            "change_score": round(semantic_change, 1),
            "status": status,
            "status_tone": tone,
            "transition": f"{before_result['predictions'][0]['label']} → {after_result['predictions'][0]['label']}",
            "difference_map": _data_url(visual.resize((512, 512), resampling)),
            "disclaimer": "Compare Mode is a visual triage tool. Images must cover the same aligned location for meaningful interpretation.",
        }

