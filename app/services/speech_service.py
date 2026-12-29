import base64
import os
from typing import Optional

import httpx
from fastapi import HTTPException, status

from app.core.config import get_settings
from app.schemas.speech import TranscriptionResponse

GEMINI_STT_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
]

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def _infer_gcp_encoding(ext: str) -> str:
    mapping = {
        ".wav": "LINEAR16",
        ".mp3": "MP3",
        ".ogg": "OGG_OPUS",
        ".webm": "WEBM_OPUS",
    }
    return mapping.get(ext.lower(), "ENCODING_UNSPECIFIED")


def _infer_audio_mime(ext: str) -> str:
    mapping = {
        ".wav": "audio/wav",
        ".mp3": "audio/mpeg",
        ".m4a": "audio/mp4",
        ".aac": "audio/aac",
        ".ogg": "audio/ogg",
        ".webm": "audio/webm",
    }
    return mapping.get(ext.lower(), "audio/wav")


async def _transcribe_with_gemini(
    audio_bytes: bytes,
    file_ext: str,
    api_key: str,
    language_code: str,
) -> TranscriptionResponse:
    """Transcribe speech audio using Gemini multimodal audio understanding."""
    body = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {
                        "text": (
                            "Transcribe the spoken English audio verbatim into plain text. "
                            "Return ONLY the exact words spoken, without commentary or timestamps. "
                            "If no speech is audible, return an empty string."
                        )
                    },
                    {
                        "inlineData": {
                            "mimeType": _infer_audio_mime(file_ext),
                            "data": base64.b64encode(audio_bytes).decode("ascii"),
                        }
                    },
                ],
            }
        ],
        "generationConfig": {"temperature": 0.0},
    }

    last_status = 502
    resp = None
    async with httpx.AsyncClient(timeout=30.0) as client:
        for model in GEMINI_STT_MODELS:
            try:
                r = await client.post(
                    f"{GEMINI_API_BASE}/{model}:generateContent?key={api_key}",
                    json=body,
                )
            except httpx.TimeoutException:
                continue
            if r.status_code == 200:
                resp = r
                break
            last_status = r.status_code
            if r.status_code not in (404, 429, 500, 503):
                break

    if resp is None:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Audio transcription failed (status {last_status}). Please try again.",
        )

    candidates = resp.json().get("candidates", [])
    transcript = ""
    if candidates:
        parts = candidates[0].get("content", {}).get("parts", [])
        transcript = "".join(p.get("text", "") for p in parts).strip()

    return TranscriptionResponse(
        transcript=transcript,
        confidence=None,
        language_code=language_code,
    )


async def transcribe_audio_google(
    audio_bytes: bytes,
    file_ext: str,
    language_code: str = "en-US",
) -> TranscriptionResponse:
    """Transcribe speech via Google Cloud Speech-to-Text, or Gemini if GCP STT is not configured."""
    settings = get_settings()
    creds_path = settings.google_application_credentials
    gemini_key = settings.resolved_gemini_key

    if not creds_path or not os.path.exists(creds_path):
        if gemini_key:
            return await _transcribe_with_gemini(
                audio_bytes=audio_bytes,
                file_ext=file_ext,
                api_key=gemini_key,
                language_code=language_code,
            )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Speech transcription is not configured on the server. "
                "Set GOOGLE_APPLICATION_CREDENTIALS or GEMINI_API_KEY in backend/.env and restart uvicorn."
            ),
        )

    try:
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        credentials = service_account.Credentials.from_service_account_file(
            creds_path,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        credentials.refresh(Request())
        access_token = credentials.token
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to authenticate with Google Cloud Speech-to-Text: {exc}",
        )

    config_payload = {
        "encoding": _infer_gcp_encoding(file_ext),
        "languageCode": language_code,
        "enableAutomaticPunctuation": True,
        "model": "default",
    }
    if file_ext.lower() == ".wav":
        config_payload["sampleRateHertz"] = 16000

    body = {
        "config": config_payload,
        "audio": {"content": base64.b64encode(audio_bytes).decode("ascii")},
    }

    async with httpx.AsyncClient(timeout=25.0) as client:
        try:
            resp = await client.post(
                "https://speech.googleapis.com/v1/speech:recognize",
                headers={"Authorization": f"Bearer {access_token}"},
                json=body,
            )
        except httpx.TimeoutException:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail="Speech-to-Text service timed out. Please try again.",
            )

    if resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Speech transcription service returned an error.",
        )

    data = resp.json()
    results = data.get("results", [])
    if not results:
        return TranscriptionResponse(
            transcript="",
            confidence=None,
            language_code=language_code,
        )

    transcripts = []
    confidences = []
    for res in results:
        alts = res.get("alternatives", [])
        if alts:
            transcripts.append(alts[0].get("transcript", ""))
            if alts[0].get("confidence") is not None:
                confidences.append(float(alts[0]["confidence"]))

    avg_conf: Optional[float] = (
        round(sum(confidences) / len(confidences), 3) if confidences else None
    )
    return TranscriptionResponse(
        transcript=" ".join(t for t in transcripts if t).strip(),
        confidence=avg_conf,
        language_code=language_code,
    )
