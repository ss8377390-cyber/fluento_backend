from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class ExampleSentence(BaseModel):
    sentence: str
    sentence_ta: str = ""
    audio_url: str = ""


class VocabularyEntry(BaseModel):
    word_id: str
    word: str
    english_meaning: str
    tamil_meaning: str
    part_of_speech: str
    phonetic: str
    audio_url: str = ""
    example_sentences: List[ExampleSentence] = Field(default_factory=list)
    synonyms: List[str] = Field(default_factory=list)
    antonyms: List[str] = Field(default_factory=list)
    difficulty_level: str = "beginner"
    related_words: List[str] = Field(default_factory=list)


class UserWordState(BaseModel):
    word_id: str
    bookmarked: bool = False
    learned: bool = False
    difficult: bool = False
    review_count: int = 0
    updated_at: Optional[datetime] = None


class VocabularyItemWithState(VocabularyEntry):
    bookmarked: bool = False
    learned: bool = False
    difficult: bool = False


class DailyVocabularyResponse(BaseModel):
    date: str
    words: List[VocabularyItemWithState]
    learned_count: int
    total_count: int


class DictionarySearchResponse(BaseModel):
    query: str
    results: List[VocabularyItemWithState]
    suggestions: List[str] = Field(default_factory=list)


class BookmarkRequest(BaseModel):
    word_id: str = Field(min_length=1, max_length=64)
    bookmarked: bool
    difficult: Optional[bool] = None


class LearnWordRequest(BaseModel):
    word_id: str = Field(min_length=1, max_length=64)
    learned: bool
    difficult: Optional[bool] = None
