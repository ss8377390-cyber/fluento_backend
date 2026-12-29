from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends

from app.core.security import AuthenticatedUser, get_current_user
from app.repositories.user_repository import UserRepository
from app.schemas.challenge import AchievementBadge
from app.schemas.dashboard import DailyActivityPoint, DashboardSummaryResponse
from app.schemas.progress import (
    MonthlyProgressResponse,
    PersonalizedRecommendationsResponse,
    ProgressAnalyticsResponse,
    WeeklyProgressResponse,
)
from app.services.gamification_service import GamificationService
from app.services.progress_service import ProgressService
from app.services.vocabulary_service import VocabularyService

router = APIRouter(prefix="/progress", tags=["Progress & Dashboard"])


@router.get("/dashboard", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    user_repo = UserRepository()
    vocab_service = VocabularyService(user_repo=user_repo)

    profile = user_repo.get_user(current_user.uid)
    prefs = user_repo.get_preferences(current_user.uid)
    daily = vocab_service.get_daily_vocabulary(current_user.uid)

    db = user_repo.db
    pron_docs = list(
        db.collection("pronunciation_results")
        .where("uid", "==", current_user.uid)
        .stream()
    )
    pron_scores = [
        float(d.to_dict().get("overall_score", 0.0))
        for d in pron_docs
        if d.to_dict().get("overall_score") is not None
    ]
    pron_avg = round(sum(pron_scores) / len(pron_scores), 1) if pron_scores else 0.0

    speaking_docs = list(
        db.collection("speaking_sessions")
        .where("uid", "==", current_user.uid)
        .stream()
    )

    challenge_doc = db.collection("challenge_progress").document(current_user.uid).get()
    challenge_day = 1
    if challenge_doc.exists:
        challenge_day = int((challenge_doc.to_dict() or {}).get("current_day", 1))

    now = datetime.now(timezone.utc)
    weekly_points = []
    for offset in range(6, -1, -1):
        day_dt = now - timedelta(days=offset)
        day_key = day_dt.strftime("%Y-%m-%d")
        prog_doc = (
            db.collection("learning_progress")
            .document(f"{current_user.uid}_{day_key}")
            .get()
        )
        prog_data = prog_doc.to_dict() if prog_doc.exists else {}
        words_count = int(prog_data.get("words_learned", 0))
        if offset == 0 and words_count == 0:
            words_count = daily.learned_count
        weekly_points.append(
            DailyActivityPoint(
                day=day_dt.strftime("%a"),
                words_learned=words_count,
                minutes_practiced=int(prog_data.get("minutes_practiced", 0)),
            )
        )

    display_name = profile.display_name if profile else (current_user.name or "Learner")
    return DashboardSummaryResponse(
        welcome_message=f"Ready to build your fluency today, {display_name}?",
        display_name=display_name,
        learning_level=profile.learning_level.value if profile else "beginner",
        preferred_language=profile.preferred_language.value if profile else "en",
        daily_goal_minutes=prefs.daily_learning_minutes,
        today_vocab_learned=daily.learned_count,
        today_vocab_total=daily.total_count,
        speaking_practice_completed=len(speaking_docs),
        daily_streak=profile.current_streak if profile else 0,
        total_words_learned=profile.total_words_learned if profile else 0,
        xp_points=profile.xp_points if profile else 0,
        pronunciation_score_avg=pron_avg,
        weekly_activity=weekly_points,
        challenge_day=challenge_day,
    )


@router.get("/analytics", response_model=ProgressAnalyticsResponse)
async def get_progress_analytics(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    return ProgressService().get_analytics(current_user.uid)


@router.get("/weekly", response_model=WeeklyProgressResponse)
async def get_weekly_progress(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    return ProgressService().get_weekly_progress(current_user.uid)


@router.get("/monthly", response_model=MonthlyProgressResponse)
async def get_monthly_progress(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    return ProgressService().get_monthly_progress(current_user.uid)


@router.get("/recommendations", response_model=PersonalizedRecommendationsResponse)
async def get_personalized_recommendations(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    return ProgressService().get_recommendations(current_user.uid)


@router.get("/achievements", response_model=List[AchievementBadge])
async def get_achievements(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    return GamificationService().list_badges(current_user.uid)
