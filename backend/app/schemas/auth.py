"""Authentication and user profile schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import normalize_email


def _validate_password_strength(password: str) -> str:
    if len(password) < 10:
        raise ValueError("Password must be at least 10 characters long")
    if len(password) > 128:
        raise ValueError("Password must not exceed 128 characters")
    if not any(ch.islower() for ch in password):
        raise ValueError("Password must include at least one lowercase letter")
    if not any(ch.isupper() for ch in password):
        raise ValueError("Password must include at least one uppercase letter")
    if not any(ch.isdigit() for ch in password):
        raise ValueError("Password must include at least one digit")
    return password


class RegisterRequest(BaseModel):
    """User registration request payload."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)

    @field_validator("full_name")
    @classmethod
    def clean_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Full name must be at least 2 characters")
        return cleaned

    @field_validator("email")
    @classmethod
    def normalize_email_field(cls, value: EmailStr) -> str:
        return normalize_email(str(value))

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return _validate_password_strength(value)


class LoginRequest(BaseModel):
    """User login request payload."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email_field(cls, value: EmailStr) -> str:
        return normalize_email(str(value))


class ChangePasswordRequest(BaseModel):
    """Authenticated password change request payload."""

    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=10, max_length=128)

    @field_validator("new_password")
    @classmethod
    def check_password_strength(cls, value: str) -> str:
        return _validate_password_strength(value)


class UserResponse(BaseModel):
    """Safe user profile representation (excludes password hash)."""

    id: UUID
    full_name: str
    email: str
    status: str
    email_verified: bool
    created_at: datetime
    last_login_at: datetime | None


class AuthSessionResponse(BaseModel):
    """Authentication response payload for login, register, and refresh."""

    user: UserResponse
    session_id: UUID
    expires_at: datetime
    csrf_token: str


class MessageResponse(BaseModel):
    """Simple confirmation response."""

    message: str
