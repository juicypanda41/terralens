from io import BytesIO
from pathlib import Path

from app import app


DEMO_ROOT = Path(__file__).resolve().parents[1] / "static" / "demo"


def test_health_and_model_card():
    with app.test_client() as client:
        health = client.get("/api/health")
        card = client.get("/api/model-card")
    assert health.status_code == 200
    assert health.json["ready"] is True
    assert card.status_code == 200
    assert card.json["samples"] == 27000
    assert card.json["accuracy"] > 85


def test_analysis_and_comparison_endpoints():
    forest = (DEMO_ROOT / "forest-1.jpg").read_bytes()
    residential = (DEMO_ROOT / "residential-1.jpg").read_bytes()
    with app.test_client() as client:
        analysis = client.post(
            "/api/analyze",
            data={"image": (BytesIO(forest), "forest.jpg")},
            content_type="multipart/form-data",
        )
        comparison = client.post(
            "/api/compare",
            data={
                "before": (BytesIO(forest), "before.jpg"),
                "after": (BytesIO(residential), "after.jpg"),
            },
            content_type="multipart/form-data",
        )
    assert analysis.status_code == 200
    assert analysis.json["predictions"][0]["label"] == "Forest"
    assert analysis.json["heatmap"].startswith("data:image/png;base64,")
    assert len(analysis.json["similar"]) == 3
    assert comparison.status_code == 200
    assert comparison.json["transition"] == "Forest → Residential"
    assert 0 <= comparison.json["change_score"] <= 100


def test_public_samples_and_invalid_uploads():
    river = (DEMO_ROOT / "river-5.jpg").read_bytes()
    with app.test_client() as client:
        analysis = client.post(
            "/api/analyze",
            data={"image": (BytesIO(river), "river.jpg")},
            content_type="multipart/form-data",
        )
        missing = client.post("/api/analyze", data={}, content_type="multipart/form-data")
        invalid = client.post(
            "/api/analyze",
            data={"image": (BytesIO(b"not an image"), "invalid.jpg")},
            content_type="multipart/form-data",
        )

    assert analysis.status_code == 200
    assert analysis.json["predictions"][0]["label"] == "River"
    assert missing.status_code == 400
    assert missing.json["error"] == "Missing required image"
    assert invalid.status_code == 400
    assert invalid.json["error"] == "Image must be a valid image"
