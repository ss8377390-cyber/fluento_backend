from fastapi.testclient import TestClient

from app.main import app
from app.services.gemini_service import CONVERSATION_MODES, parse_json_payload

client = TestClient(app)


def test_ten_conversation_modes_defined():
    assert len(CONVERSATION_MODES) == 10
    titles = {m.title for m in CONVERSATION_MODES}
    assert "Job Interview" in titles
    assert "HR Interview" in titles
    assert "Office Meetings" in titles


def test_parse_json_payload_strips_markdown_fences():
    fenced = '```json\n{"reply": "Hello!", "gentle_tip": ""}\n```'
    parsed = parse_json_payload(fenced)
    assert parsed["reply"] == "Hello!"


def test_ai_and_one_minute_routes_require_auth():
    assert client.get("/api/v1/ai/modes").status_code == 401
    assert client.post("/api/v1/ai/conversation", json={"message": "hi"}).status_code == 401
    assert client.get("/api/v1/speech/one-minute/topics").status_code == 401
    assert client.get("/api/v1/speech/one-minute/history").status_code == 401
