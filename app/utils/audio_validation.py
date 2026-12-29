from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

ALLOWED_AUDIO_EXTENSIONS = {
    ".wav": "audio/wav",
    ".mp3": "audio/mpeg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
    ".webm": "audio/webm",
}

ALLOWED_MIME_TYPES = {
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/aac",
    "audio/ogg",
    "audio/webm",
    "application/octet-stream",  # fallback when mobile multipart omits MIME
}


async def validate_audio_upload(
    file: UploadFile,
    max_size_mb: int = 10,
) -> Tuple[bytes, str, str]:
    """Validate uploaded audio file extension, MIME type, and size."""
    filename = file.filename or "recording.wav"
    ext = Path(filename).suffix.lower() or ".wav"
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}.",
        )

    raw_content_type = (file.content_type or ALLOWED_AUDIO_EXTENSIONS[ext]).lower()
    content_type = raw_content_type.split(";")[0].strip()
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid audio MIME type '{content_type}'.",
        )

    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty. Please record your voice and try again.",
        )

    max_bytes = max_size_mb * 1024 * 1024
    if len(audio_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio file exceeds the {max_size_mb} MB size limit.",
        )

    resolved_mime = (
        ALLOWED_AUDIO_EXTENSIONS[ext]
        if content_type == "application/octet-stream"
        else content_type
    )
    return audio_bytes, ext, resolved_mime
