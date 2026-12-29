import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.user import AssessmentAnswer, LearningLevel, LevelAssessmentRequest
from app.services.assessment_service import evaluate_assessment, get_assessment_questions

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_protected_routes_require_auth():
    assert client.get("/api/v1/users/me").status_code == 401
    assert client.get("/api/v1/vocabulary/daily").status_code == 401


def test_end_to_end_register_login_assessment_and_learning_flow():
    # Use a unique test email so tests remain repeatable against local SQLite
    import uuid

    unique_email = f"learner_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Asha",
            "email": unique_email,
            "password": "password123",
            "preferred_language": "ta",
        },
    )
    assert reg.status_code == 200
    reg_data = reg.json()
    assert reg_data["access_token"]
    assert reg_data["user"]["email"] == unique_email

    # Login with same credentials
    login = client.post(
        "/api/v1/auth/login",
        json={"email": unique_email, "password": "password123"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Submit preferences + assessment
    pref = client.put(
        "/api/v1/users/me/preferences",
        headers=headers,
        json={"daily_learning_minutes": 20, "preferred_language": "ta"},
    )
    assert pref.status_code == 200

    assess = client.post(
        "/api/v1/users/assessment/submit",
        headers=headers,
        json={
            "answers": [{"question_id": "q1", "selected_index": 0}],
            "speaking_confidence": 4,
        },
    )
    assert assess.status_code == 200

    # Daily vocabulary + quiz + SRS + dashboard + challenge
    daily = client.get("/api/v1/vocabulary/daily", headers=headers)
    assert daily.status_code == 200
    assert len(daily.json()["words"]) == 10

    quiz = client.get("/api/v1/quiz/daily", headers=headers)
    assert quiz.status_code == 200
    assert len(quiz.json()["questions"]) == 8

    dash = client.get("/api/v1/progress/dashboard", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["display_name"] == "Asha"

    chal = client.get("/api/v1/challenge/30-days", headers=headers)
    assert chal.status_code == 200
    assert len(chal.json()["days"]) == 30

    # Delete test account cleanly
    deleted = client.delete("/api/v1/users/me", headers=headers)
    assert deleted.status_code == 204


def test_assessment_questions_count():
    questions = get_assessment_questions()
    assert len(questions) == 10


def test_assessment_evaluation_levels():
    low_req = LevelAssessmentRequest(
        answers=[AssessmentAnswer(question_id="q1", selected_index=3)],
        speaking_confidence=1,
    )
    low_res = evaluate_assessment(low_req)
    assert low_res.assigned_level == LearningLevel.BEGINNER
    assert "not an official CEFR certification" in low_res.disclaimer

    correct_indices = [0, 1, 2, 0, 1, 1, 2, 0, 2, 1]
    high_req = LevelAssessmentRequest(
        answers=[
            AssessmentAnswer(question_id=f"q{i+1}", selected_index=idx)
            for i, idx in enumerate(correct_indices)
        ],
        speaking_confidence=5,
    )
    high_res = evaluate_assessment(high_req)
    assert high_res.assigned_level == LearningLevel.ADVANCED
    assert high_res.score == 10
    assert high_res.accuracy_percent == 100.0
