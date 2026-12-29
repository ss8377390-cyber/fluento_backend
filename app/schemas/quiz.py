from datetime import datetime
from enum import Enum
from typing import List

from pydantic import BaseModel, Field


class QuizQuestionType(str, Enum):
    WORD_MEANING = "word_meaning"
    SYNONYM = "synonym"
    ANTONYM = "antonym"
    FILL_BLANK = "fill_blank"
    AUDIO_IDENTIFICATION = "audio_identification"
    SENTENCE_FORMATION = "sentence_formation"


class QuizQuestionStored(BaseModel):
    question_id: str
    word_id: str
    question_type: QuizQuestionType
    prompt: str
    audio_text: str = ""
    options: List[str]
    correct_index: int
    explanation: str
    explanation_ta: str = ""


class QuizQuestionPublic(BaseModel):
    question_id: str
    word_id: str
    question_type: QuizQuestionType
    prompt: str
    audio_text: str = ""
    options: List[str]


class DailyQuizResponse(BaseModel):
    quiz_id: str
    questions: List[QuizQuestionPublic]


class QuizAnswerSubmission(BaseModel):
    question_id: str
    selected_index: int = Field(ge=0, le=5)


class QuizSubmitRequest(BaseModel):
    quiz_id: str
    answers: List[QuizAnswerSubmission] = Field(min_length=1)


class QuizRetryRequest(BaseModel):
    question_ids: List[str] = Field(min_length=1)


class QuizQuestionFeedback(BaseModel):
    question_id: str
    word_id: str
    prompt: str
    options: List[str]
    selected_index: int
    correct_index: int
    is_correct: bool
    explanation: str
    explanation_ta: str = ""


class QuizSubmitResponse(BaseModel):
    attempt_id: str
    quiz_id: str
    score: int
    total: int
    accuracy_percent: float
    xp_earned: int
    feedback: List[QuizQuestionFeedback]
    incorrect_question_ids: List[str] = Field(default_factory=list)
    newly_unlocked_badges: List[str] = Field(default_factory=list)


class QuizAttemptSummary(BaseModel):
    attempt_id: str
    quiz_id: str
    score: int
    total: int
    accuracy_percent: float
    incorrect_question_ids: List[str] = Field(default_factory=list)
    created_at: datetime
