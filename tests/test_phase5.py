import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.vocabulary import VocabularyEntry
from app.services.quiz_service import build_quiz_questions
from app.services.srs_service import calculate_sm2_schedule

client = TestClient(app)


def test_sm2_schedule_prioritizes_forgotten_words():
    # Forgetting resets interval to 1 and increments lapses
    ef, interval, reps, lapses, is_diff = calculate_sm2_schedule(
        ease_factor=2.5,
        interval_days=6,
        repetitions=2,
        lapses=0,
        quality=1,
    )
    assert interval == 1
    assert reps == 0
    assert lapses == 1
    assert is_diff is True
    assert ef < 2.5

    # Remembering progresses interval cleanly
    ef2, interval2, reps2, lapses2, _ = calculate_sm2_schedule(
        ease_factor=2.5,
        interval_days=6,
        repetitions=2,
        lapses=0,
        quality=5,
    )
    assert interval2 == 15
    assert reps2 == 3
    assert lapses2 == 0
    assert ef2 >= 2.5


def test_build_quiz_questions_from_verified_seed():
    seed_path = Path(__file__).resolve().parent.parent / "data" / "dictionary_seed.json"
    with seed_path.open("r", encoding="utf-8") as f:
        entries = [VocabularyEntry(**item) for item in json.load(f)]

    questions = build_quiz_questions(entries, count=8)
    assert len(questions) == 8
    for q in questions:
        assert len(q.options) == 4
        assert 0 <= q.correct_index < 4


def test_phase5_routes_require_auth():
    assert client.get("/api/v1/quiz/daily").status_code == 401
    assert client.get("/api/v1/vocabulary/srs/due").status_code == 401
    assert client.get("/api/v1/challenge/30-days").status_code == 401
    assert client.get("/api/v1/progress/achievements").status_code == 401
