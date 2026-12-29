import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.core.config import get_settings
from app.core.security import AuthenticatedUser, get_current_user
from app.repositories.speaking_repository import SpeakingRepository
from app.repositories.speech_repository import SpeechRepository
from app.schemas.ai_tutor import (
    GrammarMistake,
    OneMinuteAnalysisResponse,
    OneMinuteTopic,
)
from app.schemas.speech import (
    PronunciationAssessmentResponse,
    SpeechHistoryResponse,
    TranscriptionResponse,
)
from app.services.gemini_service import analyze_one_minute_speech_ai
from app.services.pronunciation_service import assess_pronunciation_azure
from app.services.speech_service import transcribe_audio_google
from app.utils.audio_validation import validate_audio_upload

router = APIRouter(prefix="/speech", tags=["Speech & Pronunciation"])

_ONE_MINUTE_TOPICS: List[OneMinuteTopic] = [
    OneMinuteTopic(
        topic_id="daily_routine",
        title="My Daily Routine",
        prompt_hint="Describe how your typical morning, work/study day, and evening flow.",
    ),
    OneMinuteTopic(
        topic_id="favourite_person",
        title="My Favourite Person",
        prompt_hint="Talk about someone you admire and why they inspire you.",
    ),
    OneMinuteTopic(
        topic_id="career_goals",
        title="My Career Goals",
        prompt_hint="Share what role you aim for and the skills you are building.",
    ),
    OneMinuteTopic(
        topic_id="college_life",
        title="My College Life",
        prompt_hint="Recall memorable classes, friends, or lessons from college.",
    ),
    OneMinuteTopic(
        topic_id="technology",
        title="Technology in Everyday Life",
        prompt_hint="Discuss how smartphones or AI help—and challenge—us daily.",
    ),
    OneMinuteTopic(
        topic_id="social_media",
        title="Social Media",
        prompt_hint="Share positive uses and drawbacks of social media today.",
    ),
    OneMinuteTopic(
        topic_id="hometown",
        title="My Hometown",
        prompt_hint="Describe the culture, food, and places that make your hometown special.",
    ),
    OneMinuteTopic(
        topic_id="future_plans",
        title="My Future Plans",
        prompt_hint="Talk about where you see yourself in the next two years.",
    ),
]


def get_speech_repo() -> SpeechRepository:
    return SpeechRepository()


def get_speaking_repo() -> SpeakingRepository:
    return SpeakingRepository()


@router.post("/transcribe", response_model=TranscriptionResponse)
async def transcribe_speech(
    audio: UploadFile = File(...),
    language_code: str = Form(default="en-US"),
    _: AuthenticatedUser = Depends(get_current_user),
):
    settings = get_settings()
    audio_bytes, ext, _ = await validate_audio_upload(
        audio, max_size_mb=settings.max_audio_size_mb
    )
    return await transcribe_audio_google(
        audio_bytes=audio_bytes,
        file_ext=ext,
        language_code=language_code,
    )


@router.post("/pronunciation", response_model=PronunciationAssessmentResponse)
async def assess_pronunciation(
    audio: UploadFile = File(...),
    reference_text: str = Form(..., min_length=1, max_length=500),
    locale: str = Form(default="en-US"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: SpeechRepository = Depends(get_speech_repo),
):
    settings = get_settings()
    audio_bytes, ext, mime = await validate_audio_upload(
        audio, max_size_mb=settings.max_audio_size_mb
    )

    result_id = str(uuid.uuid4())
    storage_path = repo.upload_user_audio(
        uid=current_user.uid,
        session_id=result_id,
        audio_bytes=audio_bytes,
        file_ext=ext,
        content_type=mime,
    )

    result = await assess_pronunciation_azure(
        audio_bytes=audio_bytes,
        reference_text=reference_text.strip(),
        result_id=result_id,
        locale=locale,
        content_type=mime,
        audio_storage_path=storage_path,
    )
    repo.save_pronunciation_result(current_user.uid, result)
    return result


@router.get("/history", response_model=SpeechHistoryResponse)
async def get_speech_history(
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: SpeechRepository = Depends(get_speech_repo),
):
    history = repo.get_pronunciation_history(current_user.uid)
    avg = (
        round(sum(h.overall_score for h in history) / len(history), 1)
        if history
        else 0.0
    )
    return SpeechHistoryResponse(
        pronunciation_history=history,
        average_score=avg,
    )


@router.get("/one-minute/topics", response_model=List[OneMinuteTopic])
async def get_one_minute_topics(
    _: AuthenticatedUser = Depends(get_current_user),
):
    return _ONE_MINUTE_TOPICS


@router.post("/one-minute", response_model=OneMinuteAnalysisResponse)
async def submit_one_minute_speech(
    audio: UploadFile = File(...),
    topic: str = Form(..., min_length=1, max_length=160),
    duration_seconds: int = Form(default=60, ge=5, le=120),
    preferred_language: str = Form(default="en"),
    current_user: AuthenticatedUser = Depends(get_current_user),
    speech_repo: SpeechRepository = Depends(get_speech_repo),
    speaking_repo: SpeakingRepository = Depends(get_speaking_repo),
):
    settings = get_settings()
    audio_bytes, ext, mime = await validate_audio_upload(
        audio, max_size_mb=settings.max_audio_size_mb
    )
    session_id = str(uuid.uuid4())
    speech_repo.upload_user_audio(
        uid=current_user.uid,
        session_id=session_id,
        audio_bytes=audio_bytes,
        file_ext=ext,
        content_type=mime,
    )

    transcription = await transcribe_audio_google(
        audio_bytes=audio_bytes,
        file_ext=ext,
        language_code="en-US",
    )
    transcript = transcription.transcript.strip()
    if not transcript:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No clear speech was detected in your recording. Please try again in a quiet environment.",
        )

    word_count = len(transcript.split())
    wpm = round((word_count / max(duration_seconds, 1)) * 60.0, 1)

    # Optional real pronunciation check via Azure when configured
    pronunciation_score = None
    if settings.resolved_azure_key and settings.azure_speech_region:
        try:
            pa = await assess_pronunciation_azure(
                audio_bytes=audio_bytes,
                reference_text=transcript[:480],
                result_id=f"{session_id}_pa",
                locale="en-US",
                content_type=mime,
            )
            pronunciation_score = pa.overall_score
        except Exception:
            pronunciation_score = None

    ai_analysis = await analyze_one_minute_speech_ai(
        topic=topic,
        transcript=transcript,
        word_count=word_count,
        wpm=wpm,
        preferred_language=preferred_language,
    )
    mistakes = [
        GrammarMistake(**m)
        for m in ai_analysis.get("grammar_mistakes", [])
        if isinstance(m, dict) and "original" in m and "correction" in m
    ]

    result = OneMinuteAnalysisResponse(
        session_id=session_id,
        topic=topic,
        transcript=transcript,
        duration_seconds=duration_seconds,
        word_count=word_count,
        words_per_minute=wpm,
        grammar_mistakes=mistakes,
        vocabulary_highlights=[
            str(v) for v in ai_analysis.get("vocabulary_highlights", [])
        ],
        better_expressions=[
            str(e) for e in ai_analysis.get("better_expressions", [])
        ],
        fluency_indicators=[
            str(f) for f in ai_analysis.get("fluency_indicators", [])
        ],
        personalized_feedback=str(ai_analysis.get("personalized_feedback", "")),
        pronunciation_score=pronunciation_score,
        created_at=datetime.now(timezone.utc),
    )
    speaking_repo.save_one_minute_attempt(current_user.uid, result)
    return result


@router.get("/one-minute/history", response_model=List[OneMinuteAnalysisResponse])
async def get_one_minute_history(
    current_user: AuthenticatedUser = Depends(get_current_user),
    speaking_repo: SpeakingRepository = Depends(get_speaking_repo),
):
    return speaking_repo.get_one_minute_history(current_user.uid)
