from typing import List

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.database import delete_auth_account
from app.core.security import AuthenticatedUser, get_current_user
from app.repositories.user_repository import UserRepository
from app.schemas.user import (
    AssessmentQuestion,
    LevelAssessmentRequest,
    LevelAssessmentResult,
    UserPreferences,
    UserPreferencesUpdate,
    UserProfile,
    UserProfileUpdate,
)
from app.services.assessment_service import evaluate_assessment, get_assessment_questions

router = APIRouter(prefix="/users", tags=["Users & Onboarding"])


def get_user_repo() -> UserRepository:
    return UserRepository()


@router.get("/me", response_model=UserProfile)
async def get_my_profile(
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repo),
):
    profile = repo.get_user(current_user.uid)
    if profile is None:
        profile, _ = repo.upsert_user_on_auth(
            uid=current_user.uid,
            email=current_user.email,
            display_name=current_user.name,
            photo_url=current_user.picture,
            email_verified=current_user.email_verified,
        )
    return profile


@router.patch("/me", response_model=UserProfile)
async def update_my_profile(
    payload: UserProfileUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repo),
):
    updated = repo.update_user(current_user.uid, payload)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User profile not found.",
        )
    return updated


@router.get("/me/preferences", response_model=UserPreferences)
async def get_my_preferences(
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repo),
):
    return repo.get_preferences(current_user.uid)


@router.put("/me/preferences", response_model=UserPreferences)
async def update_my_preferences(
    payload: UserPreferencesUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repo),
):
    return repo.update_preferences(current_user.uid, payload)


@router.get("/assessment/questions", response_model=List[AssessmentQuestion])
async def fetch_assessment_questions(
    _: AuthenticatedUser = Depends(get_current_user),
):
    return get_assessment_questions()


@router.post("/assessment/submit", response_model=LevelAssessmentResult)
async def submit_assessment(
    payload: LevelAssessmentRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repo),
):
    result = evaluate_assessment(payload)
    repo.mark_assessment_completed(current_user.uid, result.assigned_level)
    return result


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_account(
    current_user: AuthenticatedUser = Depends(get_current_user),
    repo: UserRepository = Depends(get_user_repo),
):
    """Delete user's Firestore data and Firebase Authentication account."""
    repo.delete_user_data(current_user.uid)
    delete_auth_account(current_user.uid)
    return None
