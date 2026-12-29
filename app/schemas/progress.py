from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.dashboard import DailyActivityPoint


class WeeklyProgressResponse(BaseModel):
    days: List[DailyActivityPoint]
    total_words_this_week: int
    total_minutes_this_week: int


class MonthlyProgressResponse(BaseModel):
    weeks: List[DailyActivityPoint]
    total_words_this_month: int
    total_minutes_this_month: int


class LearningRecommendationItem(BaseModel):
    category: str  # vocabulary | revision | pronunciation | speaking | grammar
    title: str
    reason: str
    action_route: str


class PersonalizedRecommendationsResponse(BaseModel):
    recommendations: List[LearningRecommendationItem]
    based_on_summary: str


class ProgressAnalyticsResponse(BaseModel):
    total_words_learned: int
    vocabulary_retention_percent: float
    quiz_average_percent: float
    pronunciation_average_score: float
    speaking_practice_minutes: int
    daily_streak: int
    xp_points: int
    pronunciation_scores_history: List[float] = Field(default_factory=list)
    quiz_scores_history: List[float] = Field(default_factory=list)


class NotificationPreferences(BaseModel):
    uid: str
    daily_vocabulary: bool = True
    speaking_reminders: bool = True
    revision_reminders: bool = True
    streak_reminders: bool = True
    weekly_progress: bool = True
    challenge_milestones: bool = True
    reminder_time: str = "20:00"
    fcm_token: str = ""
    updated_at: Optional[datetime] = None


class NotificationPreferencesUpdate(BaseModel):
    daily_vocabulary: Optional[bool] = None
    speaking_reminders: Optional[bool] = None
    revision_reminders: Optional[bool] = None
    streak_reminders: Optional[bool] = None
    weekly_progress: Optional[bool] = None
    challenge_milestones: Optional[bool] = None
    reminder_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")


class RegisterFcmTokenRequest(BaseModel):
    fcm_token: str = Field(min_length=10, max_length=1024)
