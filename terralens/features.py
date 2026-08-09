"""Fast, explainable feature extraction for 64x64 RGB satellite imagery."""

from __future__ import annotations

from typing import Iterable

import numpy as np
from PIL import Image

IMAGE_SIZE = 64


def prepare_image(image: Image.Image) -> np.ndarray:
    """Return a normalized 64x64 RGB array."""
    resampling = getattr(Image, "Resampling", Image).BILINEAR
    return np.asarray(image.convert("RGB").resize((IMAGE_SIZE, IMAGE_SIZE), resampling), dtype=np.float32) / 255.0


def _histogram(values: np.ndarray, bins: int = 12) -> np.ndarray:
    hist, _ = np.histogram(values, bins=bins, range=(0.0, 1.0), density=False)
    hist = hist.astype(np.float32)
    return hist / max(float(hist.sum()), 1.0)


def _rgb_to_hsv(rgb: np.ndarray) -> np.ndarray:
    """Vectorized RGB-to-HSV conversion without an additional dependency."""
    maximum = rgb.max(axis=2)
    minimum = rgb.min(axis=2)
    delta = maximum - minimum
    hue = np.zeros_like(maximum)
    nonzero = delta > 1e-8

    red = (maximum == rgb[:, :, 0]) & nonzero
    green = (maximum == rgb[:, :, 1]) & nonzero
    blue = (maximum == rgb[:, :, 2]) & nonzero
    hue[red] = ((rgb[:, :, 1][red] - rgb[:, :, 2][red]) / delta[red]) % 6
    hue[green] = (rgb[:, :, 2][green] - rgb[:, :, 0][green]) / delta[green] + 2
    hue[blue] = (rgb[:, :, 0][blue] - rgb[:, :, 1][blue]) / delta[blue] + 4
    hue /= 6.0

    saturation = np.divide(delta, maximum, out=np.zeros_like(delta), where=maximum > 1e-8)
    return np.stack([hue, saturation, maximum], axis=2)


def extract_features(image: Image.Image) -> np.ndarray:
    """Create color, spatial, edge, and frequency descriptors for one image."""
    rgb = prepare_image(image)
    gray = rgb @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    hsv = _rgb_to_hsv(rgb)

    features: list[float] = []

    # Global color moments and quantiles.
    for channel in range(3):
        values = rgb[:, :, channel]
        features.extend([values.mean(), values.std(), *np.quantile(values, [0.1, 0.25, 0.5, 0.75, 0.9])])
        features.extend(_histogram(values, bins=12))

    # Hue, saturation, and brightness distributions.
    for channel in range(3):
        values = hsv[:, :, channel]
        features.extend([values.mean(), values.std()])
        features.extend(_histogram(values, bins=10))

    # A 4x4 spatial pyramid preserves coarse layout.
    for row in range(4):
        for col in range(4):
            patch = rgb[row * 16 : (row + 1) * 16, col * 16 : (col + 1) * 16]
            features.extend(patch.mean(axis=(0, 1)))
            features.extend(patch.std(axis=(0, 1)))

    # Edge energy and orientation summarize roads, fields, and dense structures.
    dx = np.diff(gray, axis=1, append=gray[:, -1:])
    dy = np.diff(gray, axis=0, append=gray[-1:, :])
    magnitude = np.sqrt(dx * dx + dy * dy)
    orientation = (np.arctan2(dy, dx) + np.pi) / (2 * np.pi)
    features.extend([magnitude.mean(), magnitude.std(), np.quantile(magnitude, 0.9)])
    features.extend(_histogram(orientation, bins=12))
    for row in range(4):
        for col in range(4):
            patch = magnitude[row * 16 : (row + 1) * 16, col * 16 : (col + 1) * 16]
            features.extend([patch.mean(), patch.std()])

    # Low-frequency Fourier energy captures repeated crop and urban textures.
    spectrum = np.abs(np.fft.rfft2(gray - gray.mean()))
    spectrum = np.log1p(spectrum)
    for row in range(4):
        for col in range(4):
            patch = spectrum[row * 8 : (row + 1) * 8, col * 4 : (col + 1) * 4]
            features.append(float(patch.mean()))

    vector = np.asarray(features, dtype=np.float32)
    return np.nan_to_num(vector, nan=0.0, posinf=0.0, neginf=0.0)


def extract_batch(images: Iterable[Image.Image]) -> np.ndarray:
    return np.vstack([extract_features(image) for image in images])

