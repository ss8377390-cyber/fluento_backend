from typing import List

from pydantic import BaseModel


class DailyActivityPoint(BaseModel):
    day: str  # e.g., Mon, Tue
    words_learned: int
    minutes_practiced: int


class DashboardSummaryResponse(BaseModel):
    welcome_message: str
    display_name: str
    learning_level: str
    preferred_language: str
    daily_goal_minutes: int
    today_vocab_learned: int
    today_vocab_total: int
    speaking_practice_completed: int
    daily_streak: int
    total_words_learned: int
    xp_points: int
    pronunciation_score_avg: float
    weekly_activity: List[DailyActivityPoint]
    challenge_day: int
    challenge_total_days: int = 30
