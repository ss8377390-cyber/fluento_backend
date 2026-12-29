from datetime import datetime, timezone
from typing import List, Optional

from fastapi import HTTPException, status

from app.repositories.user_repository import UserRepository
from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.vocabulary import (
    DailyVocabularyResponse,
    DictionarySearchResponse,
    UserWordState,
    VocabularyEntry,
    VocabularyItemWithState,
)


def filter_and_rank_words(
    words: List[VocabularyEntry], query: str, limit: int = 20
) -> tuple[List[VocabularyEntry], List[str]]:
    """Deterministic prefix + substring search and suggestion builder."""
    q = query.strip().lower()
    if not q:
        sorted_words = sorted(words, key=lambda w: w.word)
        return sorted_words[:limit], [w.word for w in sorted_words[:6]]

    prefix_matches: List[VocabularyEntry] = []
    contains_matches: List[VocabularyEntry] = []

    for w in words:
        word_l = w.word.lower()
        meaning_l = w.english_meaning.lower()
        if word_l.startswith(q):
            prefix_matches.append(w)
        elif q in word_l or q in meaning_l or q in w.tamil_meaning.lower():
            contains_matches.append(w)

    prefix_matches.sort(key=lambda w: w.word)
    contains_matches.sort(key=lambda w: w.word)
    combined = (prefix_matches + contains_matches)[:limit]
    suggestions = [w.word for w in (prefix_matches + contains_matches)[:6]]
    return combined, suggestions


class VocabularyService:
    """Business logic for Daily 10 Vocabulary, Dictionary Search, and Bookmarks."""

    def __init__(
        self,
        vocab_repo: Optional[VocabularyRepository] = None,
        user_repo: Optional[UserRepository] = None,
    ) -> None:
        self.vocab_repo = vocab_repo or VocabularyRepository()
        self.user_repo = user_repo or UserRepository()

    def get_daily_vocabulary(self, uid: str) -> DailyVocabularyResponse:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        user = self.user_repo.get_user(uid)
        level = user.learning_level.value if user else "beginner"

        word_ids = self.vocab_repo.get_daily_word_ids(uid, today, level)
        all_map = {w.word_id: w for w in self.vocab_repo.list_all_words()}
        entries = [all_map[wid] for wid in word_ids if wid in all_map]
        states = self.vocab_repo.get_user_word_states(uid)
        items = self.vocab_repo.attach_user_state(entries, states)

        learned_count = sum(1 for item in items if item.learned)
        return DailyVocabularyResponse(
            date=today,
            words=items,
            learned_count=learned_count,
            total_count=len(items),
        )

    def search_dictionary(
        self, uid: str, query: str, record_history: bool = True
    ) -> DictionarySearchResponse:
        all_words = self.vocab_repo.list_all_words()
        matched, suggestions = filter_and_rank_words(all_words, query)
        if record_history and query.strip():
            self.vocab_repo.record_search_history(uid, query)
        states = self.vocab_repo.get_user_word_states(uid)
        items = self.vocab_repo.attach_user_state(matched, states)
        return DictionarySearchResponse(
            query=query,
            results=items,
            suggestions=suggestions,
        )

    def get_suggestions(self, query: str) -> List[str]:
        all_words = self.vocab_repo.list_all_words()
        _, suggestions = filter_and_rank_words(all_words, query, limit=8)
        return suggestions

    def get_word_detail(self, uid: str, word_id: str) -> VocabularyItemWithState:
        entry = self.vocab_repo.get_word(word_id)
        if entry is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vocabulary word not found.",
            )
        states = self.vocab_repo.get_user_word_states(uid)
        return self.vocab_repo.attach_user_state([entry], states)[0]

    def set_bookmark(
        self,
        uid: str,
        word_id: str,
        bookmarked: bool,
        difficult: Optional[bool] = None,
    ) -> UserWordState:
        if self.vocab_repo.get_word(word_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vocabulary word not found.",
            )
        state, _ = self.vocab_repo.upsert_user_word_state(
            uid, word_id, bookmarked=bookmarked, difficult=difficult
        )
        return state

    def mark_learned(
        self,
        uid: str,
        word_id: str,
        learned: bool,
        difficult: Optional[bool] = None,
    ) -> UserWordState:
        if self.vocab_repo.get_word(word_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Vocabulary word not found.",
            )
        state, newly_learned = self.vocab_repo.upsert_user_word_state(
            uid, word_id, learned=learned, difficult=difficult
        )

        # Update user's total_words_learned and XP when newly learned
        if newly_learned:
            user = self.user_repo.get_user(uid)
            if user is not None:
                doc_ref = self.user_repo.db.collection("users").document(uid)
                doc_ref.update(
                    {
                        "total_words_learned": user.total_words_learned + 1,
                        "xp_points": user.xp_points + 10,
                        "updated_at": datetime.now(timezone.utc),
                    }
                )
        return state

    def get_saved_words(self, uid: str) -> List[VocabularyItemWithState]:
        states = self.vocab_repo.get_user_word_states(uid)
        saved_ids = [
            wid for wid, st in states.items() if st.bookmarked or st.difficult
        ]
        all_map = {w.word_id: w for w in self.vocab_repo.list_all_words()}
        entries = [all_map[wid] for wid in saved_ids if wid in all_map]
        return self.vocab_repo.attach_user_state(entries, states)
