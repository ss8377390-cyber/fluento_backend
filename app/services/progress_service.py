from datetime import datetime, timedelta, timezone
from typing import List

from app.repositories.user_repository import UserRepository
from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.dashboard import DailyActivityPoint
from app.schemas.progress import (
    LearningRecommendationItem,
    MonthlyProgressResponse,
    PersonalizedRecommendationsResponse,
    ProgressAnalyticsResponse,
    WeeklyProgressResponse,
)
from app.services.srs_service import SRSService


def build_recommendations_from_metrics(
    *,
    due_revision_count: int,
    forgotten_count: int,
    quiz_avg: float,
    pron_avg: float,
    speaking_count: int,
    streak: int,
) -> List[LearningRecommendationItem]:
    """Generate personalized recommendations strictly from actual user history."""
    recs: List[LearningRecommendationItem] = []

    if due_revision_count > 0 or forgotten_count > 0:
        recs.append(
            LearningRecommendationItem(
                category="revision",
                title=f"Revise {due_revision_count} Due Vocabulary Words",
                reason=(
                    f"You have {forgotten_count} frequently forgotten or difficult words ready for spaced repetition."
                    if forgotten_count > 0
                    else "Timed revision keeps your vocabulary retention strong."
                ),
                action_route="/srs",
            )
        )

    if pron_avg == 0.0 or pron_avg < 78.0:
        recs.append(
            LearningRecommendationItem(
                category="pronunciation",
                title="Practice Phoneme Articulation",
                reason=(
                    "Complete your first voice pronunciation check to track accuracy."
                    if pron_avg == 0.0
                    else f"Your pronunciation average is {pron_avg}%. Focus on clear word stress and slow playback."
                ),
                action_route="/pronunciation",
            )
        )

    if quiz_avg == 0.0 or quiz_avg < 80.0:
        recs.append(
            LearningRecommendationItem(
                category="vocabulary",
                title="Take Today's Vocabulary Quiz",
                reason=(
                    "Test your recall across meanings, synonyms, and fill-in-the-blanks."
                    if quiz_avg == 0.0
                    else f"Your quiz average is {quiz_avg}%. Practicing contextual usage will raise retention."
                ),
                action_route="/quiz",
            )
        )

    if speaking_count < 3:
        recs.append(
            LearningRecommendationItem(
                category="speaking",
                title="Try a 1-Minute Speaking Topic",
                reason="Short daily speaking sessions build fluency and reduce hesitation.",
                action_route="/one-minute-speaking",
            )
        )

    recs.append(
        LearningRecommendationItem(
            category="grammar",
            title="Roleplay With AI Speaking Tutor",
            reason=(
                "Keep your momentum going!"
                if streak >= 3
                else "Practice real-world interviews or daily conversations with gentle grammar tips."
            ),
            action_route="/ai-tutor",
        )
    )
    return recs


class ProgressService:
    """Aggregates separate analytics metrics and personalized recommendations."""

    def __init__(self) -> None:
        self.user_repo = UserRepository()
        self.vocab_repo = VocabularyRepository()
        self.srs_service = SRSService(self.vocab_repo)

    def get_analytics(self, uid: str) -> ProgressAnalyticsResponse:
        db = self.user_repo.db
        profile = self.user_repo.get_user(uid)
        srs = self.srs_service.get_due_queue(uid)

        quiz_docs = list(db.collection("quiz_attempts").where("uid", "==", uid).stream())
        quiz_items = [d.to_dict() or {} for d in quiz_docs]
        quiz_items.sort(key=lambda x: x.get("created_at") or datetime.min.replace(tzinfo=timezone.utc))
        quiz_scores = [float(x.get("accuracy_percent", 0.0)) for x in quiz_items]
        quiz_avg = round(sum(quiz_scores) / len(quiz_scores), 1) if quiz_scores else 0.0

        pron_docs = list(
            db.collection("pronunciation_results").where("uid", "==", uid).stream()
        )
        pron_items = [d.to_dict() or {} for d in pron_docs]
        pron_items.sort(key=lambda x: x.get("created_at") or datetime.min.replace(tzinfo=timezone.utc))
        pron_scores = [float(x.get("overall_score", 0.0)) for x in pron_items]
        pron_avg = round(sum(pron_scores) / len(pron_scores), 1) if pron_scores else 0.0

        speaking_docs = list(
            db.collection("speaking_sessions").where("uid", "==", uid).stream()
        )
        speaking_secs = sum(
            int((d.to_dict() or {}).get("duration_seconds", 120))
            for d in speaking_docs
        )

        return ProgressAnalyticsResponse(
            total_words_learned=profile.total_words_learned if profile else 0,
            vocabulary_retention_percent=srs.retention_percent,
            quiz_average_percent=quiz_avg,
            pronunciation_average_score=pron_avg,
            speaking_practice_minutes=max(0, round(speaking_secs / 60)),
            daily_streak=profile.current_streak if profile else 0,
            xp_points=profile.xp_points if profile else 0,
            pronunciation_scores_history=pron_scores[-10:],
            quiz_scores_history=quiz_scores[-10:],
        )

    def get_weekly_progress(self, uid: str) -> WeeklyProgressResponse:
        db = self.user_repo.db
        now = datetime.now(timezone.utc)
        points: List[DailyActivityPoint] = []
        total_words = 0
        total_mins = 0

        for offset in range(6, -1, -1):
            dt = now - timedelta(days=offset)
            doc = db.collection("learning_progress").document(
                f"{uid}_{dt.strftime('%Y-%m-%d')}"
            ).get()
            data = doc.to_dict() if doc.exists else {}
            w = int(data.get("words_learned", 0))
            m = int(data.get("minutes_practiced", 0))
            total_words += w
            total_mins += m
            points.append(
                DailyActivityPoint(
                    day=dt.strftime("%a"),
                    words_learned=w,
                    minutes_practiced=m,
                )
            )

        return WeeklyProgressResponse(
            days=points,
            total_words_this_week=total_words,
            total_minutes_this_week=total_mins,
        )

    def get_monthly_progress(self, uid: str) -> MonthlyProgressResponse:
        db = self.user_repo.db
        now = datetime.now(timezone.utc)
        weeks: List[DailyActivityPoint] = []
        total_words = 0
        total_mins = 0

        for week_idx in range(3, -1, -1):
            w_sum = 0
            m_sum = 0
            for d_idx in range(7):
                dt = now - timedelta(days=week_idx * 7 + d_idx)
                doc = db.collection("learning_progress").document(
                    f"{uid}_{dt.strftime('%Y-%m-%d')}"
                ).get()
                if doc.exists:
                    data = doc.to_dict() or {}
                    w_sum += int(data.get("words_learned", 0))
                    m_sum += int(data.get("minutes_practiced", 0))
            total_words += w_sum
            total_mins += m_sum
            weeks.append(
                DailyActivityPoint(
                    day=f"W{4 - week_idx}",
                    words_learned=w_sum,
                    minutes_practiced=m_sum,
                )
            )

        return MonthlyProgressResponse(
            weeks=weeks,
            total_words_this_month=total_words,
            total_minutes_this_month=total_mins,
        )

    def get_recommendations(self, uid: str) -> PersonalizedRecommendationsResponse:
        analytics = self.get_analytics(uid)
        srs = self.srs_service.get_due_queue(uid)
        speaking_docs = list(
            self.user_repo.db.collection("speaking_sessions")
            .where("uid", "==", uid)
            .stream()
        )

        recs = build_recommendations_from_metrics(
            due_revision_count=srs.total_due,
            forgotten_count=srs.forgotten_count,
            quiz_avg=analytics.quiz_average_percent,
            pron_avg=analytics.pronunciation_average_score,
            speaking_count=len(speaking_docs),
            streak=analytics.daily_streak,
        )
        return PersonalizedRecommendationsResponse(
            recommendations=recs,
            based_on_summary=(
                f"Tailored from {analytics.total_words_learned} words learned, "
                f"{analytics.quiz_average_percent}% quiz avg, and "
                f"{analytics.pronunciation_average_score}% pronunciation avg."
            ),
        )
