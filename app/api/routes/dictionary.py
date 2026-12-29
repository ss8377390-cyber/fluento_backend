from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.vocabulary import DictionarySearchResponse
from app.services.tts_service import synthesize_speech_mp3
from app.services.vocabulary_service import VocabularyService

router = APIRouter(prefix="/dictionary", tags=["Dictionary & Audio"])


def get_vocab_service() -> VocabularyService:
    return VocabularyService()


@router.get("/search", response_model=DictionarySearchResponse)
async def dictionary_search(
    q: str = Query(default="", max_length=80),
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.search_dictionary(current_user.uid, q)


@router.get("/suggestions", response_model=List[str])
async def dictionary_suggestions(
    q: str = Query(default="", max_length=80),
    _: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.get_suggestions(q)


@router.get("/tts")
async def synthesize_pronunciation(
    text: str = Query(min_length=1, max_length=250),
    slow: bool = Query(default=False),
    _: AuthenticatedUser = Depends(get_current_user),
):
    audio_bytes = await synthesize_speech_mp3(text=text, slow=slow)
    if audio_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="Cloud TTS credentials are not configured; use on-device TTS.",
        )
    return Response(content=audio_bytes, media_type="audio/mpeg")
