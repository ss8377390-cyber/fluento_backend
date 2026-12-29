import base64
import os
from typing import Optional

import httpx

from app.core.config import get_settings


async def synthesize_speech_mp3(
    text: str,
    slow: bool = False,
    language_code: str = "en-US",
) -> Optional[bytes]:
    """Synthesize pronunciation audio using Google Cloud Text-to-Speech if configured.

    Returns MP3 bytes when Google Cloud credentials are available, or None so the
    client can fall back cleanly to on-device Text-to-Speech.
    """
    settings = get_settings()
    creds_path = settings.google_application_credentials
    if not creds_path or not os.path.exists(creds_path):
        return None

    try:
        import google.auth
        from google.auth.transport.requests import Request
        from google.oauth2 import service_account

        credentials = service_account.Credentials.from_service_account_file(
            creds_path,
            scopes=["https://www.googleapis.com/auth/cloud-platform"],
        )
        credentials.refresh(Request())
        token = credentials.token
    except Exception:
        return None

    speaking_rate = 0.72 if slow else 1.0
    payload = {
        "input": {"text": text},
        "voice": {"languageCode": language_code, "ssmlGender": "NEUTRAL"},
        "audioConfig": {
            "audioEncoding": "MP3",
            "speakingRate": speaking_rate,
        },
    }

    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(
            "https://texttospeech.googleapis.com/v1/text:synthesize",
            headers={"Authorization": f"Bearer {token}"},
            json=payload,
        )
        if resp.status_code != 200:
            return None
        audio_b64 = resp.json().get("audioContent")
        if not audio_b64:
            return None
        return base64.b64decode(audio_b64)
