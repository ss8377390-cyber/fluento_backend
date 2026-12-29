from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SRSReviewRequest(BaseModel):
    word_id: str = Field(min_length=1, max_length=64)
    # 0=Blackout, 1=Forgot, 2=Hard/Wrong, 3=Hard/Pass, 4=Good, 5=Easy
    quality: int = Field(ge=0, le=5)


class SRSCardItem(BaseModel):
    word_id: str
    word: str
    english_meaning: str
    tamil_meaning: str
    phonetic: str
    interval_days: int
    ease_factor: float
    repetitions: int
    lapses: int
    difficult: bool
    status: str  # new | learning | review | difficult
    next_review_at: Optional[datetime] = None


class SRSDueResponse(BaseModel):
    due_words: List[SRSCardItem]
    total_due: int
    mastered_count: int
    forgotten_count: int
    retention_percent: float
