from datetime import datetime, timezone
from typing import Any, Dict, Optional

from app.core.database import get_db_client
from app.schemas.user import (
    ExplanationLanguage,
    LearningLevel,
    UserPreferences,
    UserPreferencesUpdate,
    UserProfile,
    UserProfileUpdate,
)

USERS_COLLECTION = "users"
PREFERENCES_COLLECTION = "user_preferences"


class UserRepository:
    """Firestore data access for user profiles and preferences."""

    def __init__(self) -> None:
        self._db = None

    @property
    def db(self):
        if self._db is None:
            self._db = get_db_client()
        return self._db

    def get_user(self, uid: str) -> Optional[UserProfile]:
        doc = self.db.collection(USERS_COLLECTION).document(uid).get()
        if not doc.exists:
            return None
        return UserProfile(**doc.to_dict())

    def upsert_user_on_auth(
        self,
        uid: str,
        email: str,
        display_name: str,
        photo_url: str,
        email_verified: bool,
        preferred_language: ExplanationLanguage = ExplanationLanguage.ENGLISH,
    ) -> tuple[UserProfile, bool]:
        now = datetime.now(timezone.utc)
        doc_ref = self.db.collection(USERS_COLLECTION).document(uid)
        existing = doc_ref.get()

        if existing.exists:
            data = existing.to_dict() or {}
            updates: Dict[str, Any] = {
                "email": email or data.get("email", ""),
                "email_verified": email_verified,
                "last_login_at": now,
                "updated_at": now,
            }
            if display_name and not data.get("display_name"):
                updates["display_name"] = display_name
            if photo_url and not data.get("photo_url"):
                updates["photo_url"] = photo_url
            doc_ref.update(updates)
            merged = {**data, **updates}
            return UserProfile(**merged), False

        profile = UserProfile(
            uid=uid,
            email=email,
            display_name=display_name or (email.split("@")[0] if email else "Learner"),
            photo_url=photo_url,
            email_verified=email_verified,
            preferred_language=preferred_language,
            learning_level=LearningLevel.BEGINNER,
            onboarding_completed=False,
            assessment_completed=False,
            created_at=now,
            updated_at=now,
            last_login_at=now,
        )
        doc_ref.set(profile.model_dump())

        prefs = UserPreferences(
            uid=uid,
            preferred_language=preferred_language,
            updated_at=now,
        )
        self.db.collection(PREFERENCES_COLLECTION).document(uid).set(prefs.model_dump())
        return profile, True

    def update_user(self, uid: str, payload: UserProfileUpdate) -> Optional[UserProfile]:
        doc_ref = self.db.collection(USERS_COLLECTION).document(uid)
        existing = doc_ref.get()
        if not existing.exists:
            return None

        updates = payload.model_dump(exclude_none=True)
        updates["updated_at"] = datetime.now(timezone.utc)
        doc_ref.update(updates)
        merged = {**(existing.to_dict() or {}), **updates}
        return UserProfile(**merged)

    def mark_assessment_completed(
        self, uid: str, assigned_level: LearningLevel
    ) -> Optional[UserProfile]:
        doc_ref = self.db.collection(USERS_COLLECTION).document(uid)
        existing = doc_ref.get()
        if not existing.exists:
            return None
        updates = {
            "learning_level": assigned_level.value,
            "assessment_completed": True,
            "onboarding_completed": True,
            "updated_at": datetime.now(timezone.utc),
        }
        doc_ref.update(updates)
        merged = {**(existing.to_dict() or {}), **updates}
        return UserProfile(**merged)

    def get_preferences(self, uid: str) -> UserPreferences:
        doc = self.db.collection(PREFERENCES_COLLECTION).document(uid).get()
        if not doc.exists:
            return UserPreferences(uid=uid)
        return UserPreferences(**doc.to_dict())

    def update_preferences(
        self, uid: str, payload: UserPreferencesUpdate
    ) -> UserPreferences:
        doc_ref = self.db.collection(PREFERENCES_COLLECTION).document(uid)
        existing = doc_ref.get()
        base = existing.to_dict() if existing.exists else UserPreferences(uid=uid).model_dump()
        updates = payload.model_dump(exclude_none=True)
        updates["updated_at"] = datetime.now(timezone.utc)
        merged = {**base, **updates, "uid": uid}
        doc_ref.set(merged)

        # Keep preferred_language synced on user profile if changed
        if payload.preferred_language is not None:
            self.db.collection(USERS_COLLECTION).document(uid).set(
                {
                    "preferred_language": payload.preferred_language.value,
                    "updated_at": updates["updated_at"],
                },
                merge=True,
            )

        return UserPreferences(**merged)

    def delete_user_data(self, uid: str) -> None:
        """Delete user-owned documents across core collections."""
        self.db.collection(USERS_COLLECTION).document(uid).delete()
        self.db.collection(PREFERENCES_COLLECTION).document(uid).delete()
