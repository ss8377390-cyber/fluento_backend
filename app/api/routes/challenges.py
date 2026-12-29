from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.challenge import (
    Challenge30DaysResponse,
    ChallengeFinalReport,
    CompleteChallengeDayRequest,
)
from app.services.challenge_service import ChallengeService

router = APIRouter(prefix="/challenge", tags=["30-Day Fluency Challenge"])


def get_challenge_service() -> ChallengeService:
    return ChallengeService()


@router.get("/30-days", response_model=Challenge30DaysResponse)
async def get_30_day_challenge(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: ChallengeService = Depends(get_challenge_service),
):
    return service.get_30_day_challenge(current_user.uid)


@router.post("/complete", response_model=Challenge30DaysResponse)
async def complete_challenge_day(
    payload: CompleteChallengeDayRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: ChallengeService = Depends(get_challenge_service),
):
    return service.complete_day(current_user.uid, payload)


@router.get("/progress", response_model=ChallengeFinalReport)
async def get_challenge_progress(
    current_user: AuthenticatedUser = Depends(get_current_user),
    service: ChallengeService = Depends(get_challenge_service),
):
    return service.get_final_report(current_user.uid)
