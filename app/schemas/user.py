from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class ExplanationLanguage(str, Enum):
    """Extensible supported explanation languages."""

    ENGLISH = "en"
    TAMIL = "ta"
    # Extensible for future Indian languages (e.g., HINDI = "hi")


class LearningLevel(str, Enum):
    """Approximate learning levels (not an official CEFR certification)."""

    BEGINNER = "beginner"
    ELEMENTARY = "elementary"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class LearningObjective(str, Enum):
    VOCABULARY = "improve_vocabulary"
    PRONUNCIATION = "improve_pronunciation"
    INTERVIEWS = "prepare_for_interviews"
    DAILY_COMMUNICATION = "improve_daily_communication"
    PROFESSIONAL_COMMUNICATION = "improve_professional_communication"


class UserProfile(BaseModel):
    uid: str
    email: str = ""
    display_name: str = ""
    photo_url: str = ""
    email_verified: bool = False
    preferred_language: ExplanationLanguage = ExplanationLanguage.ENGLISH
    learning_level: LearningLevel = LearningLevel.BEGINNER
    onboarding_completed: bool = False
    assessment_completed: bool = False
    xp_points: int = 0
    current_streak: int = 0
    total_words_learned: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    last_login_at: Optional[datetime] = None


class UserProfileUpdate(BaseModel):
    display_name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    photo_url: Optional[str] = Field(default=None, max_length=500)
    preferred_language: Optional[ExplanationLanguage] = None
    learning_level: Optional[LearningLevel] = None
    onboarding_completed: Optional[bool] = None


class UserPreferences(BaseModel):
    uid: str
    age_group: Optional[str] = None
    learning_objectives: List[LearningObjective] = Field(default_factory=list)
    self_reported_proficiency: LearningLevel = LearningLevel.BEGINNER
    preferred_language: ExplanationLanguage = ExplanationLanguage.ENGLISH
    daily_learning_minutes: int = Field(default=15, ge=5, le=120)
    communication_difficulties: List[str] = Field(default_factory=list)
    daily_reminder_time: str = "20:00"
    dark_mode: bool = False
    audio_speed: float = Field(default=1.0, ge=0.5, le=1.5)
    updated_at: Optional[datetime] = None


class UserPreferencesUpdate(BaseModel):
    age_group: Optional[str] = Field(default=None, max_length=30)
    learning_objectives: Optional[List[LearningObjective]] = None
    self_reported_proficiency: Optional[LearningLevel] = None
    preferred_language: Optional[ExplanationLanguage] = None
    daily_learning_minutes: Optional[int] = Field(default=None, ge=5, le=120)
    communication_difficulties: Optional[List[str]] = None
    daily_reminder_time: Optional[str] = Field(default=None, pattern=r"^\d{2}:\d{2}$")
    dark_mode: Optional[bool] = None
    audio_speed: Optional[float] = Field(default=None, ge=0.5, le=1.5)


class AssessmentQuestion(BaseModel):
    id: str
    category: str  # vocabulary, grammar, usage, speaking_readiness
    difficulty: LearningLevel
    prompt: str
    prompt_ta: str
    options: List[str]


class AssessmentAnswer(BaseModel):
    question_id: str
    selected_index: int = Field(ge=0, le=5)


class LevelAssessmentRequest(BaseModel):
    answers: List[AssessmentAnswer]
    speaking_confidence: int = Field(default=3, ge=1, le=5)


class LevelAssessmentResult(BaseModel):
    assigned_level: LearningLevel
    score: int
    total_questions: int
    accuracy_percent: float
    summary: str
    summary_ta: str
    disclaimer: str = (
        "This is an approximate FLUENTO learning level for content personalization "
        "and is not an official CEFR certification."
    )
