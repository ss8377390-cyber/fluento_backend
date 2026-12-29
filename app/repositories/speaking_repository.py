from datetime import datetime, timezone
from typing import Any, Dict, List

from app.core.database import get_db_client
from app.schemas.ai_tutor import OneMinuteAnalysisResponse

SPEAKING_SESSIONS_COLLECTION = "speaking_sessions"


class SpeakingRepository:
    """Firestore persistence for AI tutor conversations and 1-minute speaking attempts."""

    def __init__(self) -> None:
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_db_client()
        return self._db

    def save_tutor_turn(
        self,
        *,
        uid: str,
        session_id: str,
        mode: str,
        user_message: str,
        assistant_reply: str,
    ) -> None:
        now = datetime.now(timezone.utc)
        doc_ref = self.db.collection(SPEAKING_SESSIONS_COLLECTION).document(session_id)
        existing = doc_ref.get()
        turns: List[Dict[str, Any]] = []
        if existing.exists:
            turns = list((existing.to_dict() or {}).get("turns", []))

        turns.append({"role": "user", "content": user_message, "at": now.isoformat()})
        turns.append(
            {"role": "assistant", "content": assistant_reply, "at": now.isoformat()}
        )

        doc_ref.set(
            {
                "uid": uid,
                "session_id": session_id,
                "session_type": "ai_tutor",
                "mode": mode,
                "turns": turns,
                "updated_at": now,
                "created_at": (existing.to_dict() or {}).get("created_at", now)
                if existing.exists
                else now,
            },
            merge=True,
        )

    def save_one_minute_attempt(
        self, uid: str, result: OneMinuteAnalysisResponse
    ) -> None:
        payload = result.model_dump()
        payload["uid"] = uid
        payload["session_type"] = "one_minute_speaking"
        self.db.collection(SPEAKING_SESSIONS_COLLECTION).document(
            result.session_id
        ).set(payload)

        # Award +20 XP
        user_ref = self.db.collection("users").document(uid)
        user_doc = user_ref.get()
        if user_doc.exists:
            cur_xp = int((user_doc.to_dict() or {}).get("xp_points", 0))
            user_ref.update(
                {
                    "xp_points": cur_xp + 20,
                    "updated_at": datetime.now(timezone.utc),
                }
            )

    def get_one_minute_history(
        self, uid: str, limit: int = 20
    ) -> List[OneMinuteAnalysisResponse]:
        docs = (
            self.db.collection(SPEAKING_SESSIONS_COLLECTION)
            .where("uid", "==", uid)
            .where("session_type", "==", "one_minute_speaking")
            .stream()
        )
        items = [OneMinuteAnalysisResponse(**d.to_dict()) for d in docs]
        items.sort(key=lambda x: x.created_at, reverse=True)
        return items[:limit]
