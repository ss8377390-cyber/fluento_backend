from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class PhonemeAssessment(BaseModel):
    phoneme: str
    accuracy_score: float


class WordAssessment(BaseModel):
    word: str
    accuracy_score: float
    error_type: str = "None"
    phonemes: List[PhonemeAssessment] = Field(default_factory=list)


class PronunciationAssessmentResponse(BaseModel):
    result_id: str
    reference_text: str
    recognized_text: str
    locale: str = "en-US"
    overall_score: float
    accuracy_score: float
    fluency_score: Optional[float] = None
    completeness_score: Optional[float] = None
    prosody_score: Optional[float] = None
    correctly_pronounced_words: List[str] = Field(default_factory=list)
    difficult_words: List[str] = Field(default_factory=list)
    incorrect_sounds: List[str] = Field(default_factory=list)
    word_breakdown: List[WordAssessment] = Field(default_factory=list)
    suggested_corrections: List[str] = Field(default_factory=list)
    practice_recommendations: List[str] = Field(default_factory=list)
    capability_note: str = (
        "Pronunciation scoring is powered by Azure AI Speech and depends on the "
        "selected language locale (e.g., en-US or en-IN) and supported audio capabilities."
    )
    audio_storage_path: str = ""
    created_at: datetime


class TranscriptionResponse(BaseModel):
    transcript: str
    confidence: Optional[float] = None
    language_code: str = "en-US"


class SpeechHistoryResponse(BaseModel):
    pronunciation_history: List[PronunciationAssessmentResponse] = Field(
        default_factory=list
    )
    average_score: float = 0.0


class PronunciationPrompt(BaseModel):
    prompt_id: str
    text: str
    phonetic: str = ""
    tamil_hint: str = ""
    category: str = "word"  # word | sentence
    difficulty_level: str = "beginner"
