from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.core.database import get_db_client
from app.core.security import AuthenticatedUser, get_current_user
from app.schemas.progress import (
    NotificationPreferences,
    NotificationPreferencesUpdate,
    RegisterFcmTokenRequest,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])
COLLECTION = "notification_preferences"


@router.get("/preferences", response_model=NotificationPreferences)
async def get_notification_preferences(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    db = get_db_client()
    doc = db.collection(COLLECTION).document(current_user.uid).get()
    if not doc.exists:
        return NotificationPreferences(uid=current_user.uid)
    return NotificationPreferences(**doc.to_dict())


@router.put("/preferences", response_model=NotificationPreferences)
async def update_notification_preferences(
    payload: NotificationPreferencesUpdate,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    db = get_db_client()
    doc_ref = db.collection(COLLECTION).document(current_user.uid)
    existing = doc_ref.get()
    base = (
        existing.to_dict()
        if existing.exists
        else NotificationPreferences(uid=current_user.uid).model_dump()
    )
    updates = payload.model_dump(exclude_none=True)
    updates["updated_at"] = datetime.now(timezone.utc)
    merged = {**base, **updates, "uid": current_user.uid}
    doc_ref.set(merged)
    return NotificationPreferences(**merged)


@router.post("/token", response_model=NotificationPreferences)
async def register_device_token(
    payload: RegisterFcmTokenRequest,
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    db = get_db_client()
    doc_ref = db.collection(COLLECTION).document(current_user.uid)
    existing = doc_ref.get()
    base = (
        existing.to_dict()
        if existing.exists
        else NotificationPreferences(uid=current_user.uid).model_dump()
    )
    merged = {
        **base,
        "uid": current_user.uid,
        "fcm_token": payload.fcm_token,
        "updated_at": datetime.now(timezone.utc),
    }
    doc_ref.set(merged)
    return NotificationPreferences(**merged)


@router.post("/test")
async def send_test_notification(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Confirm active reminder preferences for the user."""
    db = get_db_client()
    doc = db.collection(COLLECTION).document(current_user.uid).get()
    prefs = doc.to_dict() if doc.exists else NotificationPreferences(uid=current_user.uid).model_dump()
    return {
        "status": "scheduled",
        "reminder_time": prefs.get("reminder_time", "20:00"),
        "message": "Daily reminder preferences are active.",
    }
