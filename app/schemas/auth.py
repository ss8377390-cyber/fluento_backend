import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.schemas.user import ExplanationLanguage, UserProfile

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _validate_email(v: str) -> str:
    cleaned = v.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValueError("Please enter a valid email address.")
    return cleaned


class RegisterRequest(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)
    email: str
    password: str = Field(min_length=6, max_length=128)
    preferred_language: ExplanationLanguage = ExplanationLanguage.ENGLISH

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class ForgotPasswordRequest(BaseModel):
    email: str

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class ResetPasswordRequest(BaseModel):
    email: str
    reset_code: str = Field(min_length=4, max_length=12)
    new_password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        return _validate_email(v)


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserProfile
    is_new_user: bool = False
    message: str = "Authenticated successfully."


class ForgotPasswordResponse(BaseModel):
    message: str
    dev_reset_code: Optional[str] = None


class VerifyTokenResponse(BaseModel):
    uid: str
    email: str
    email_verified: bool
    provider: str
