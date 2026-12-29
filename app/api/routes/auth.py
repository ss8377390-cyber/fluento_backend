import random
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import get_settings
from app.core.database import get_sqlite_connection
from app.core.security import (
    AuthenticatedUser,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.repositories.user_repository import UserRepository
from app.schemas.auth import (
    AuthResponse,
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    VerifyTokenResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def get_user_repo() -> UserRepository:
    return UserRepository()


@router.post("/register", response_model=AuthResponse)
async def register_user(
    payload: RegisterRequest,
    repo: UserRepository = Depends(get_user_repo),
):
    """Create a new local account with hashed password and return a JWT."""
    email_norm = payload.email.strip().lower()
    conn = get_sqlite_connection()
    existing = conn.execute(
        "SELECT uid FROM auth_accounts WHERE email = ?", (email_norm,)
    ).fetchone()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account already exists with this email address.",
        )

    uid = str(uuid.uuid4())
    pw_hash, salt = hash_password(payload.password)
    now_iso = datetime.now(timezone.utc).isoformat()
    display_name = payload.display_name.strip()

    conn.execute(
        """
        INSERT INTO auth_accounts (uid, email, password_hash, password_salt, display_name, email_verified, created_at)
        VALUES (?, ?, ?, ?, ?, 1, ?)
        """,
        (uid, email_norm, pw_hash, salt, display_name, now_iso),
    )
    conn.commit()

    profile, is_new = repo.upsert_user_on_auth(
        uid=uid,
        email=email_norm,
        display_name=display_name,
        photo_url="",
        email_verified=True,
        preferred_language=payload.preferred_language,
    )
    token = create_access_token(
        uid=uid, email=email_norm, display_name=display_name, email_verified=True
    )
    return AuthResponse(
        access_token=token,
        user=profile,
        is_new_user=is_new,
        message="Account registered successfully.",
    )


@router.post("/login", response_model=AuthResponse)
async def login_user(
    payload: LoginRequest,
    repo: UserRepository = Depends(get_user_repo),
):
    """Verify email and password against SQLite and issue a JWT."""
    email_norm = payload.email.strip().lower()
    conn = get_sqlite_connection()
    row = conn.execute(
        "SELECT uid, email, password_hash, password_salt, display_name, email_verified FROM auth_accounts WHERE email = ?",
        (email_norm,),
    ).fetchone()
    if row is None or not verify_password(
        payload.password, row["password_hash"], row["password_salt"]
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password. Please check and try again.",
        )

    profile, is_new = repo.upsert_user_on_auth(
        uid=row["uid"],
        email=row["email"],
        display_name=row["display_name"],
        photo_url="",
        email_verified=bool(row["email_verified"]),
    )
    token = create_access_token(
        uid=row["uid"],
        email=row["email"],
        display_name=row["display_name"],
        email_verified=bool(row["email_verified"]),
    )
    return AuthResponse(
        access_token=token,
        user=profile,
        is_new_user=is_new,
        message="Signed in successfully.",
    )


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
async def forgot_password(payload: ForgotPasswordRequest):
    """Generate a time-limited password reset code."""
    email_norm = payload.email.strip().lower()
    conn = get_sqlite_connection()
    row = conn.execute(
        "SELECT uid FROM auth_accounts WHERE email = ?", (email_norm,)
    ).fetchone()
    if row is None:
        return ForgotPasswordResponse(
            message="If an account exists for that email, a reset code has been generated."
        )

    code = f"{random.randint(100000, 999999)}"
    expires = (datetime.now(timezone.utc) + timedelta(minutes=15)).isoformat()
    conn.execute(
        """
        INSERT INTO password_resets (email, reset_code, expires_at)
        VALUES (?, ?, ?)
        ON CONFLICT(email) DO UPDATE SET reset_code = excluded.reset_code, expires_at = excluded.expires_at
        """,
        (email_norm, code, expires),
    )
    conn.commit()

    settings = get_settings()
    return ForgotPasswordResponse(
        message="Reset code generated. Enter the 6-digit code below to set a new password.",
        dev_reset_code=code if settings.app_env == "development" else None,
    )


@router.post("/reset-password")
async def reset_password(payload: ResetPasswordRequest):
    """Verify reset code and update the user's password."""
    email_norm = payload.email.strip().lower()
    conn = get_sqlite_connection()
    row = conn.execute(
        "SELECT reset_code, expires_at FROM password_resets WHERE email = ?",
        (email_norm,),
    ).fetchone()
    if row is None or row["reset_code"] != payload.reset_code.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset code.",
        )

    expires_at = datetime.fromisoformat(row["expires_at"])
    if datetime.now(timezone.utc) > expires_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset code has expired. Please request a new one.",
        )

    pw_hash, salt = hash_password(payload.new_password)
    conn.execute(
        "UPDATE auth_accounts SET password_hash = ?, password_salt = ? WHERE email = ?",
        (pw_hash, salt, email_norm),
    )
    conn.execute("DELETE FROM password_resets WHERE email = ?", (email_norm,))
    conn.commit()
    return {"message": "Password updated successfully. You can now sign in."}


@router.post("/verify", response_model=VerifyTokenResponse)
async def verify_session(
    current_user: AuthenticatedUser = Depends(get_current_user),
):
    """Verify the active JWT session."""
    return VerifyTokenResponse(
        uid=current_user.uid,
        email=current_user.email,
        email_verified=current_user.email_verified,
        provider=current_user.provider,
    )
