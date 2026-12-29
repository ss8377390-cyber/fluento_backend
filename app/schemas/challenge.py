from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ChallengeDayPlan(BaseModel):
    day: int
    title: str
    vocab_word_ids: List[str]
    pronunciation_phrase: str
    vocabulary_exercise: str
    speaking_prompt: str
    is_weekly_assessment: bool = False
    completed: bool = False


class Challenge30DaysResponse(BaseModel):
    current_day: int
    completed_days: int
    total_days: int = 30
    days: List[ChallengeDayPlan]
    completion_badge_earned: bool = False


class CompleteChallengeDayRequest(BaseModel):
    day: int = Field(ge=1, le=30)
    vocab_done: bool = True
    pronunciation_done: bool = True
    exercise_done: bool = True
    speaking_done: bool = True


class ChallengeFinalReport(BaseModel):
    days_completed: int
    total_days: int = 30
    total_vocabulary_learned: int
    vocabulary_retention_percent: float
    quiz_average_percent: float
    pronunciation_average_score: float
    speaking_sessions_completed: int
    consistency_percent: float
    badge_earned: bool
    summary: str


class AchievementBadge(BaseModel):
    badge_id: str
    title: str
    description: str
    xp_reward: int
    unlocked: bool = False
    unlocked_at: Optional[datetime] = None
