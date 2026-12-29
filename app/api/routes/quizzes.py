from typing import List

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.quiz import (
    DailyQuizResponse,
    QuizAttemptSummary,
    QuizRetryRequest,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from app.services.quiz_service import QuizService

router = APIRouter(prefix="/quiz", tags=["Quizzes"])


def get_quiz_service() -> QuizService:
    return QuizService()


@router.get("/daily", response_model=DailyQuizResponse)
async def get_daily_quiz(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: QuizService = Depends(get_quiz_service),
):
    return service.generate_daily_quiz(current_user.uid)


@router.post("/retry", response_model=DailyQuizResponse)
async def retry_incorrect_questions(
    payload: QuizRetryRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: QuizService = Depends(get_quiz_service),
):
    return service.build_retry_quiz(current_user.uid, payload.question_ids)


@router.post("/submit", response_model=QuizSubmitResponse)
async def submit_quiz(
    payload: QuizSubmitRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: QuizService = Depends(get_quiz_service),
):
    return service.submit_quiz(current_user.uid, payload)


@router.get("/history", response_model=List[QuizAttemptSummary])
async def get_quiz_history(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: QuizService = Depends(get_quiz_service),
):
    return service.get_history(current_user.uid)
