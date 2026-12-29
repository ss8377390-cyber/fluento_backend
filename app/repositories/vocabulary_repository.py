import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from app.core.database import get_db_client
from app.schemas.vocabulary import (
    UserWordState,
    VocabularyEntry,
    VocabularyItemWithState,
)

VOCAB_COLLECTION = "vocabulary"
DAILY_VOCAB_COLLECTION = "daily_vocabulary"
BOOKMARKS_COLLECTION = "bookmarks"
SEARCH_HISTORY_COLLECTION = "search_history"
SEED_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "dictionary_seed.json"


class VocabularyRepository:
    """Firestore repository for dictionary entries, daily vocabulary, and bookmarks."""

    def __init__(self) -> None:
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_db_client()
        return self._db

    def _ensure_seeded(self) -> List[VocabularyEntry]:
        docs = list(self.db.collection(VOCAB_COLLECTION).stream())
        if docs:
            return [VocabularyEntry(**d.to_dict()) for d in docs]

        with SEED_FILE.open("r", encoding="utf-8") as f:
            raw_entries = json.load(f)

        batch = self.db.batch()
        entries: List[VocabularyEntry] = []
        for item in raw_entries:
            entry = VocabularyEntry(**item)
            doc_ref = self.db.collection(VOCAB_COLLECTION).document(entry.word_id)
            batch.set(doc_ref, entry.model_dump())
            entries.append(entry)
        batch.commit()
        return entries

    def list_all_words(self) -> List[VocabularyEntry]:
        return self._ensure_seeded()

    def get_word(self, word_id: str) -> Optional[VocabularyEntry]:
        doc = self.db.collection(VOCAB_COLLECTION).document(word_id.lower()).get()
        if doc.exists:
            return VocabularyEntry(**doc.to_dict())
        # Ensure dictionary is seeded and retry once
        self._ensure_seeded()
        doc = self.db.collection(VOCAB_COLLECTION).document(word_id.lower()).get()
        return VocabularyEntry(**doc.to_dict()) if doc.exists else None

    def get_user_word_states(self, uid: str) -> Dict[str, UserWordState]:
        docs = (
            self.db.collection(BOOKMARKS_COLLECTION)
            .where("uid", "==", uid)
            .stream()
        )
        states: Dict[str, UserWordState] = {}
        for d in docs:
            data = d.to_dict() or {}
            word_id = data.get("word_id")
            if word_id:
                states[word_id] = UserWordState(**data)
        return states

    def get_daily_word_ids(self, uid: str, date_str: str, level: str) -> List[str]:
        doc_id = f"{uid}_{date_str}"
        doc_ref = self.db.collection(DAILY_VOCAB_COLLECTION).document(doc_id)
        doc = doc_ref.get()
        if doc.exists:
            return list((doc.to_dict() or {}).get("word_ids", []))

        all_words = self.list_all_words()
        # Prioritize words matching user's level, then fill up to 10
        prioritized = [w for w in all_words if w.difficulty_level == level]
        others = [w for w in all_words if w.difficulty_level != level]
        selected = (prioritized + others)[:10]
        word_ids = [w.word_id for w in selected]

        doc_ref.set(
            {
                "uid": uid,
                "date": date_str,
                "word_ids": word_ids,
                "created_at": datetime.now(timezone.utc),
            }
        )
        return word_ids

    def upsert_user_word_state(
        self,
        uid: str,
        word_id: str,
        *,
        bookmarked: Optional[bool] = None,
        learned: Optional[bool] = None,
        difficult: Optional[bool] = None,
    ) -> tuple[UserWordState, bool]:
        """Update bookmark/learned/difficult flags. Returns (state, newly_learned)."""
        doc_id = f"{uid}_{word_id}"
        doc_ref = self.db.collection(BOOKMARKS_COLLECTION).document(doc_id)
        existing = doc_ref.get()
        now = datetime.now(timezone.utc)

        data = existing.to_dict() if existing.exists else {}
        was_learned = bool(data.get("learned", False))

        new_state = {
            "uid": uid,
            "word_id": word_id,
            "bookmarked": bookmarked if bookmarked is not None else bool(data.get("bookmarked", False)),
            "learned": learned if learned is not None else was_learned,
            "difficult": difficult if difficult is not None else bool(data.get("difficult", False)),
            "review_count": int(data.get("review_count", 0)) + (1 if learned else 0),
            "updated_at": now,
        }
        doc_ref.set(new_state)
        newly_learned = bool(new_state["learned"]) and not was_learned
        return UserWordState(**new_state), newly_learned

    def record_search_history(self, uid: str, query: str) -> None:
        clean = query.strip().lower()
        if not clean:
            return
        doc_id = f"{uid}_{clean[:40]}"
        self.db.collection(SEARCH_HISTORY_COLLECTION).document(doc_id).set(
            {
                "uid": uid,
                "query": clean,
                "searched_at": datetime.now(timezone.utc),
            }
        )

    def get_search_history(self, uid: str, limit: int = 10) -> List[str]:
        docs = (
            self.db.collection(SEARCH_HISTORY_COLLECTION)
            .where("uid", "==", uid)
            .stream()
        )
        items = [d.to_dict() for d in docs]
        items.sort(
            key=lambda x: x.get("searched_at") or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        return [i["query"] for i in items[:limit] if i.get("query")]

    def attach_user_state(
        self,
        entries: List[VocabularyEntry],
        states: Dict[str, UserWordState],
    ) -> List[VocabularyItemWithState]:
        result: List[VocabularyItemWithState] = []
        for entry in entries:
            st = states.get(entry.word_id)
            result.append(
                VocabularyItemWithState(
                    **entry.model_dump(),
                    bookmarked=st.bookmarked if st else False,
                    learned=st.learned if st else False,
                    difficult=st.difficult if st else False,
                )
            )
        return result
