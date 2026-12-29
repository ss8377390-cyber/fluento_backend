from datetime import datetime, timezone
from typing import List

from app.core.database import get_db_client, get_storage_bucket
from app.schemas.speech import PronunciationAssessmentResponse

PRONUNCIATION_COLLECTION = "pronunciation_results"


class SpeechRepository:
    """Stores private voice recordings in Firebase Storage and assessment results in Firestore."""

    def __init__(self) -> None:
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_db_client()
        return self._db

    def upload_user_audio(
        self,
        uid: str,
        session_id: str,
        audio_bytes: bytes,
        file_ext: str,
        content_type: str,
    ) -> str:
        """Upload user recording under private owner-scoped path in Firebase Storage."""
        storage_path = f"users/{uid}/recordings/{session_id}{file_ext}"
        try:
            bucket = get_storage_bucket()
            blob = bucket.blob(storage_path)
            blob.upload_from_string(audio_bytes, content_type=content_type)
            return storage_path
        except Exception:
            # Allow assessment flow to continue if Storage bucket is not yet provisioned
            return ""

    def save_pronunciation_result(
        self, uid: str, result: PronunciationAssessmentResponse
    ) -> None:
        payload = result.model_dump()
        payload["uid"] = uid
        self.db.collection(PRONUNCIATION_COLLECTION).document(result.result_id).set(
            payload
        )

        # Award +15 XP on user document
        user_ref = self.db.collection("users").document(uid)
        user_doc = user_ref.get()
        if user_doc.exists:
            cur_xp = int((user_doc.to_dict() or {}).get("xp_points", 0))
            user_ref.update(
                {
                    "xp_points": cur_xp + 15,
                    "updated_at": datetime.now(timezone.utc),
                }
            )

    def get_pronunciation_history(
        self, uid: str, limit: int = 25
    ) -> List[PronunciationAssessmentResponse]:
        docs = (
            self.db.collection(PRONUNCIATION_COLLECTION)
            .where("uid", "==", uid)
            .stream()
        )
        items = [PronunciationAssessmentResponse(**d.to_dict()) for d in docs]
        items.sort(key=lambda r: r.created_at, reverse=True)
        return items[:limit]
