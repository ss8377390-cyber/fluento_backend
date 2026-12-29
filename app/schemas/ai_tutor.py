from datetime import datetime
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class ConversationMode(str, Enum):
    DAILY_CONVERSATION = "daily_conversation"
    JOB_INTERVIEW = "job_interview"
    HR_INTERVIEW = "hr_interview"
    TECHNICAL_INTERVIEW = "technical_interview"
    OFFICE_MEETINGS = "office_meetings"
    SHOPPING_CONVERSATIONS = "shopping_conversations"
    TRAVEL_CONVERSATIONS = "travel_conversations"
    SELF_INTRODUCTION = "self_introduction"
    GROUP_DISCUSSION = "group_discussion"
    GENERAL_COMMUNICATION = "general_communication"


class ConversationModeInfo(BaseModel):
    mode: ConversationMode
    title: str
    description: str
    starter_prompt: str


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str = Field(min_length=1, max_length=4000)


class AIChatRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=2000)
    preferred_language: str = "en"


class AIChatResponse(BaseModel):
    reply: str


class AIConversationRequest(BaseModel):
    session_id: Optional[str] = None
    mode: ConversationMode = ConversationMode.DAILY_CONVERSATION
    message: str = Field(min_length=1, max_length=2000)
    history: List[ChatMessage] = Field(default_factory=list)
    preferred_language: str = "en"


class AIConversationResponse(BaseModel):
    session_id: str
    reply: str
    gentle_tip: str = ""
    vocabulary_suggestion: str = ""
    better_sentence: str = ""


class GrammarMistake(BaseModel):
    original: str
    correction: str
    explanation: str


class AIFeedbackRequest(BaseModel):
    session_id: Optional[str] = None
    mode: ConversationMode = ConversationMode.DAILY_CONVERSATION
    messages: List[ChatMessage] = Field(min_length=1)
    preferred_language: str = "en"


class AIFeedbackResponse(BaseModel):
    session_id: str
    grammar_mistakes: List[GrammarMistake] = Field(default_factory=list)
    better_sentences: List[str] = Field(default_factory=list)
    new_vocabulary: List[str] = Field(default_factory=list)
    communication_feedback: str
    practice_recommendations: List[str] = Field(default_factory=list)


class OneMinuteTopic(BaseModel):
    topic_id: str
    title: str
    prompt_hint: str


class OneMinuteAnalysisResponse(BaseModel):
    session_id: str
    topic: str
    transcript: str
    duration_seconds: int
    word_count: int
    words_per_minute: float
    grammar_mistakes: List[GrammarMistake] = Field(default_factory=list)
    vocabulary_highlights: List[str] = Field(default_factory=list)
    better_expressions: List[str] = Field(default_factory=list)
    fluency_indicators: List[str] = Field(default_factory=list)
    personalized_feedback: str
    pronunciation_score: Optional[float] = None
    created_at: datetime
