from io import BytesIO

import pytest
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient
from starlette.datastructures import Headers

from app.main import app
from app.services.pronunciation_service import parse_azure_pronunciation_payload
from app.utils.audio_validation import validate_audio_upload

client = TestClient(app)


def test_speech_routes_require_auth():
    assert client.get("/api/v1/speech/history").status_code == 401
    assert client.get("/api/v1/pronunciation/prompts").status_code == 401
    assert client.post("/api/v1/speech/pronunciation").status_code == 401


def test_parse_azure_pronunciation_payload_extracts_phonemes_and_suggestions():
    sample_azure_json = {
        "RecognitionStatus": "Success",
        "NBest": [
            {
                "Display": "Could you clarify this?",
                "PronunciationAssessment": {
                    "PronScore": 81.5,
                    "AccuracyScore": 82.0,
                    "FluencyScore": 79.0,
                    "CompletenessScore": 100.0,
                    "ProsodyScore": 84.0,
                },
                "Words": [
                    {
                        "Word": "Could",
                        "PronunciationAssessment": {
                            "AccuracyScore": 95.0,
                            "ErrorType": "None",
                        },
                        "Phonemes": [
                            {"Phoneme": "k", "PronunciationAssessment": {"AccuracyScore": 96.0}}
                        ],
                    },
                    {
                        "Word": "clarify",
                        "PronunciationAssessment": {
                            "AccuracyScore": 64.0,
                            "ErrorType": "Mispronunciation",
                        },
                        "Phonemes": [
                            {"Phoneme": "k", "PronunciationAssessment": {"AccuracyScore": 85.0}},
                            {"Phoneme": "l", "PronunciationAssessment": {"AccuracyScore": 58.0}},
                        ],
                    },
                ],
            }
        ],
    }

    res = parse_azure_pronunciation_payload(
        sample_azure_json,
        result_id="res-1",
        reference_text="Could you clarify this?",
        locale="en-US",
        audio_storage_path="users/u1/recordings/res-1.wav",
    )

    assert res.overall_score == 81.5
    assert "Could" in res.correctly_pronounced_words
    assert "clarify" in res.difficult_words
    assert "/l/ in 'clarify'" in res.incorrect_sounds
    assert len(res.suggested_corrections) >= 1
    assert "Azure AI Speech" in res.capability_note


@pytest.mark.anyio
async def test_audio_upload_validation_rejects_bad_extension_and_empty():
    bad_file = UploadFile(
        file=BytesIO(b"hello"),
        filename="script.exe",
        headers=Headers({"content-type": "application/octet-stream"}),
    )
    with pytest.raises(HTTPException) as exc:
        await validate_audio_upload(bad_file, max_size_mb=10)
    assert exc.value.status_code == 400

    empty_wav = UploadFile(
        file=BytesIO(b""),
        filename="voice.wav",
        headers=Headers({"content-type": "audio/wav"}),
    )
    with pytest.raises(HTTPException) as exc2:
        await validate_audio_upload(empty_wav, max_size_mb=10)
    assert exc2.value.status_code == 400
