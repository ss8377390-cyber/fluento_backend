from typing import List

from fastapi import APIRouter, Depends, Query

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.srs import SRSCardItem, SRSDueResponse, SRSReviewRequest
from app.schemas.vocabulary import (
    BookmarkRequest,
    DailyVocabularyResponse,
    DictionarySearchResponse,
    LearnWordRequest,
    UserWordState,
    VocabularyItemWithState,
)
from app.services.srs_service import SRSService
from app.services.vocabulary_service import VocabularyService

router = APIRouter(prefix="/vocabulary", tags=["Vocabulary"])


def get_vocab_service() -> VocabularyService:
    return VocabularyService()


def get_srs_service() -> SRSService:
    return SRSService()


@router.get("/daily", response_model=DailyVocabularyResponse)
async def get_daily_vocabulary(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.get_daily_vocabulary(current_user.uid)


@router.get("/search", response_model=DictionarySearchResponse)
async def search_vocabulary(
    q: str = Query(default="", max_length=80),
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.search_dictionary(current_user.uid, q)


@router.get("/bookmarks", response_model=List[VocabularyItemWithState])
async def list_saved_words(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.get_saved_words(current_user.uid)


@router.get("/history", response_model=List[str])
async def list_search_history(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.vocab_repo.get_search_history(current_user.uid)


@router.get("/srs/due", response_model=SRSDueResponse)
async def get_srs_due_words(
    current_user: AuthenticatedUser = Depends(get_current_user),
    srs: SRSService = Depends(get_srs_service),
):
    return srs.get_due_queue(current_user.uid)


@router.post("/srs/review", response_model=SRSCardItem)
async def review_srs_word(
    payload: SRSReviewRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    srs: SRSService = Depends(get_srs_service),
):
    return srs.record_review(current_user.uid, payload.word_id, payload.quality)


@router.post("/bookmark", response_model=UserWordState)
async def bookmark_word(
    payload: BookmarkRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.set_bookmark(
        current_user.uid,
        payload.word_id,
        payload.bookmarked,
        payload.difficult,
    )


@router.post("/learn", response_model=UserWordState)
async def mark_word_learned(
    payload: LearnWordRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.mark_learned(
        current_user.uid,
        payload.word_id,
        payload.learned,
        payload.difficult,
    )


@router.get("/{word_id}", response_model=VocabularyItemWithState)
async def get_vocabulary_word(
    word_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: VocabularyService = Depends(get_vocab_service),
):
    return service.get_word_detail(current_user.uid, word_id)
