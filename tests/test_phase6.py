from fastapi.testclient import TestClient

from app.main import app
from app.services.progress_service import build_recommendations_from_metrics

client = TestClient(app)


def test_build_recommendations_prioritizes_revision_and_low_scores():
    recs = build_recommendations_from_metrics(
        due_revision_count=4,
        forgotten_count=2,
        quiz_avg=65.0,
        pron_avg=70.0,
        speaking_count=1,
        streak=2,
    )
    categories = [r.category for r in recs]
    assert "revision" in categories
    assert "pronunciation" in categories
    assert "vocabulary" in categories
    assert "speaking" in categories
    assert "grammar" in categories


def test_phase6_routes_require_auth():
    assert client.get("/api/v1/progress/analytics").status_code == 401
    assert client.get("/api/v1/progress/weekly").status_code == 401
    assert client.get("/api/v1/progress/monthly").status_code == 401
    assert client.get("/api/v1/progress/recommendations").status_code == 401
    assert client.get("/api/v1/notifications/preferences").status_code == 401
