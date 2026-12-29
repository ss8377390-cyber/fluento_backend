import uuid
from typing import List

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.repositories.speaking_repository import SpeakingRepository
from app.schemas.ai_tutor import (
    AIChatRequest,
    AIChatResponse,
    AIConversationRequest,
    AIConversationResponse,
    AIFeedbackRequest,
    AIFeedbackResponse,
    ConversationModeInfo,
)
from app.services.gemini_service import (
    CONVERSATION_MODES,
    generate_conversation_feedback,
    generate_quick_chat,
    generate_tutor_turn,
)

router = APIRouter(prefix="/ai", tags=["AI English Tutor"])


def get_speaking_repo() -> SpeakingRepository:
    return SpeakingRepository()


@router.get("/modes", response_model=List[ConversationModeInfo])
async def list_conversation_modes(
    _: AuthenticatedUser = Depends(get_current_user),
):
    return CONVERSATION_MODES


@router.post("/chat", response_model=AIChatResponse)
async def ai_chat(
    payload: AIChatRequest,
    _: AuthenticatedUser = Depends(get_current_user),
):
    reply = await generate_quick_chat(
        prompt=payload.prompt,
        preferred_language=payload.preferred_language,
    )
    return AIChatResponse(reply=reply)


@router.post("/conversation", response_model=AIConversationResponse)
async def ai_conversation(
    payload: AIConversationRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: SpeakingRepository = Depends(get_speaking_repo),
):
    session_id = payload.session_id or str(uuid.uuid4())
    turn = await generate_tutor_turn(
        mode=payload.mode,
        message=payload.message,
        history=payload.history,
        preferred_language=payload.preferred_language,
    )
    repo.save_tutor_turn(
        uid=current_user.uid,
        session_id=session_id,
        mode=payload.mode.value,
        user_message=payload.message,
        assistant_reply=turn["reply"],
    )
    return AIConversationResponse(
        session_id=session_id,
        reply=turn["reply"],
        gentle_tip=turn["gentle_tip"],
        vocabulary_suggestion=turn["vocabulary_suggestion"],
        better_sentence=turn["better_sentence"],
    )


@router.post("/feedback", response_model=AIFeedbackResponse)
async def ai_conversation_feedback(
    payload: AIFeedbackRequest,
    _: AuthenticatedUser = Depends(get_current_user),
):
    session_id = payload.session_id or str(uuid.uuid4())
    return await generate_conversation_feedback(
        session_id=session_id,
        mode=payload.mode,
        messages=payload.messages,
        preferred_language=payload.preferred_language,
    )
