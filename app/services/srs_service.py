from datetime import datetime, timedelta, timezone
from typing import List, Tuple

from app.repositories.vocabulary_repository import VocabularyRepository
from app.schemas.srs import SRSCardItem, SRSDueResponse


def calculate_sm2_schedule(
    *,
    ease_factor: float,
    interval_days: int,
    repetitions: int,
    lapses: int,
    quality: int,
) -> Tuple[float, int, int, int, bool]:
    """Configurable SM-2 spaced repetition algorithm.

    Returns (new_ease_factor, new_interval_days, new_repetitions, new_lapses, is_difficult).
    """
    if quality < 3:
        # Forgotten or difficult: reset repetitions, schedule soon (1 day), increment lapses
        new_reps = 0
        new_interval = 1
        new_lapses = lapses + 1
        new_ef = max(1.3, ease_factor - 0.2)
        return round(new_ef, 2), new_interval, new_reps, new_lapses, True

    if repetitions == 0:
        new_interval = 1
    elif repetitions == 1:
        new_interval = 6
    else:
        new_interval = max(1, round(interval_days * ease_factor))

    new_reps = repetitions + 1
    new_ef = ease_factor + (0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    new_ef = max(1.3, round(new_ef, 2))
    is_difficult = quality == 3 and lapses > 0
    return new_ef, new_interval, new_reps, lapses, is_difficult


class SRSService:
    """Manages vocabulary retention scheduling and prioritized revision queues."""

    def __init__(self, vocab_repo: VocabularyRepository | None = None) -> None:
        self.vocab_repo = vocab_repo or VocabularyRepository()

    def record_review(self, uid: str, word_id: str, quality: int) -> SRSCardItem:
        entry = self.vocab_repo.get_word(word_id)
        if entry is None:
            raise ValueError("Word not found")

        doc_id = f"{uid}_{word_id}"
        doc_ref = self.vocab_repo.db.collection("bookmarks").document(doc_id)
        existing = doc_ref.get()
        data = existing.to_dict() if existing.exists else {}

        ef = float(data.get("ease_factor", 2.5))
        interval = int(data.get("interval_days", 0))
        reps = int(data.get("repetitions", 0))
        lapses = int(data.get("lapses", 0))

        new_ef, new_interval, new_reps, new_lapses, is_diff = calculate_sm2_schedule(
            ease_factor=ef,
            interval_days=interval,
            repetitions=reps,
            lapses=lapses,
            quality=quality,
        )
        now = datetime.now(timezone.utc)
        next_review = now + timedelta(days=new_interval)
        status_label = (
            "difficult"
            if is_diff or new_lapses >= 2
            else ("review" if new_reps >= 2 else "learning")
        )

        updated = {
            "uid": uid,
            "word_id": word_id,
            "bookmarked": bool(data.get("bookmarked", False)),
            "learned": quality >= 3 or bool(data.get("learned", False)),
            "difficult": is_diff or bool(data.get("difficult", False) and quality < 4),
            "ease_factor": new_ef,
            "interval_days": new_interval,
            "repetitions": new_reps,
            "lapses": new_lapses,
            "srs_status": status_label,
            "next_review_at": next_review,
            "updated_at": now,
        }
        doc_ref.set(updated, merge=True)

        return SRSCardItem(
            word_id=entry.word_id,
            word=entry.word,
            english_meaning=entry.english_meaning,
            tamil_meaning=entry.tamil_meaning,
            phonetic=entry.phonetic,
            interval_days=new_interval,
            ease_factor=new_ef,
            repetitions=new_reps,
            lapses=new_lapses,
            difficult=bool(updated["difficult"]),
            status=status_label,
            next_review_at=next_review,
        )

    def get_due_queue(self, uid: str, limit: int = 20) -> SRSDueResponse:
        now = datetime.now(timezone.utc)
        docs = list(
            self.vocab_repo.db.collection("bookmarks")
            .where("uid", "==", uid)
            .stream()
        )
        all_map = {w.word_id: w for w in self.vocab_repo.list_all_words()}

        due_cards: List[SRSCardItem] = []
        mastered = 0
        forgotten = 0
        total_tracked = 0

        for d in docs:
            data = d.to_dict() or {}
            wid = data.get("word_id")
            if wid not in all_map:
                continue
            total_tracked += 1
            entry = all_map[wid]

            reps = int(data.get("repetitions", 0))
            lapses = int(data.get("lapses", 0))
            diff = bool(data.get("difficult", False))
            next_rev = data.get("next_review_at")
            if reps >= 2 and lapses == 0:
                mastered += 1
            if lapses > 0:
                forgotten += 1

            is_due = (
                next_rev is None
                or next_rev <= now
                or diff
                or lapses > 0
            )
            if is_due:
                due_cards.append(
                    SRSCardItem(
                        word_id=entry.word_id,
                        word=entry.word,
                        english_meaning=entry.english_meaning,
                        tamil_meaning=entry.tamil_meaning,
                        phonetic=entry.phonetic,
                        interval_days=int(data.get("interval_days", 0)),
                        ease_factor=float(data.get("ease_factor", 2.5)),
                        repetitions=reps,
                        lapses=lapses,
                        difficult=diff,
                        status=str(data.get("srs_status", "new")),
                        next_review_at=next_rev,
                    )
                )

        # Prioritize difficult and frequently forgotten words first
        due_cards.sort(
            key=lambda c: (not c.difficult, -c.lapses, c.repetitions)
        )
        retention = (
            round((mastered / total_tracked) * 100, 1) if total_tracked else 0.0
        )
        return SRSDueResponse(
            due_words=due_cards[:limit],
            total_due=len(due_cards),
            mastered_count=mastered,
            forgotten_count=forgotten,
            retention_percent=retention,
        )
