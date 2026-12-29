import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.vocabulary import VocabularyEntry
from app.services.vocabulary_service import filter_and_rank_words

client = TestClient(app)


def test_dictionary_seed_is_valid_and_bilingual():
    seed_path = Path(__file__).resolve().parent.parent / "data" / "dictionary_seed.json"
    with seed_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    assert len(data) >= 30
    entries = [VocabularyEntry(**item) for item in data]
    for entry in entries:
        assert entry.word
        assert entry.english_meaning
        assert entry.tamil_meaning
        assert entry.phonetic.startswith("/")
        assert len(entry.example_sentences) >= 1


def test_filter_and_rank_words():
    seed_path = Path(__file__).resolve().parent.parent / "data" / "dictionary_seed.json"
    with seed_path.open("r", encoding="utf-8") as f:
        entries = [VocabularyEntry(**item) for item in json.load(f)]

    results, suggestions = filter_and_rank_words(entries, "art")
    assert any(w.word == "articulate" for w in results)
    assert "articulate" in suggestions


def test_vocabulary_routes_require_auth():
    assert client.get("/api/v1/vocabulary/daily").status_code == 401
    assert client.get("/api/v1/dictionary/search?q=fluent").status_code == 401
    assert client.get("/api/v1/progress/dashboard").status_code == 401
