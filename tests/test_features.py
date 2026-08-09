import numpy as np
from PIL import Image

from terralens.features import extract_features, prepare_image


def test_prepare_image_shape_and_range():
    image = Image.new("RGB", (20, 40), (128, 64, 32))
    prepared = prepare_image(image)
    assert prepared.shape == (64, 64, 3)
    assert 0 <= prepared.min() <= prepared.max() <= 1


def test_features_are_finite_and_deterministic():
    image = Image.fromarray(np.arange(64 * 64 * 3, dtype=np.uint8).reshape(64, 64, 3))
    first = extract_features(image)
    second = extract_features(image)
    assert first.ndim == 1
    assert len(first) > 200
    assert np.isfinite(first).all()
    np.testing.assert_array_equal(first, second)

