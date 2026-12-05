"""Cryptographic utilities for password hashing, signed tokens, and session secrets."""

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import status
from jwt import PyJWTError

from app.core.config import Settings
from app.core.errors import AppException

# OWASP-aligned Argon2id configuration.
_PASSWORD_HASHER = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)

ACCESS_COOKIE_NAME = "finpilot_access_token"
REFRESH_COOKIE_NAME = "finpilot_refresh_token"
CSRF_COOKIE_NAME = "finpilot_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"


@dataclass(frozen=True, slots=True)
class AccessTokenPayload:
    """Validated claims extracted from an access JWT."""

    user_id: UUID
    session_id: UUID
    jti: str
    expires_at: datetime


def normalize_email(email: str) -> str:
    """Normalize email addresses consistently for uniqueness and lookups."""
    return email.strip().lower()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _PASSWORD_HASHER.hash(password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _PASSWORD_HASHER.verify(password_hash, plain_password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    """Check whether a stored Argon2id hash should be upgraded on login."""
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except InvalidHashError:
        return False


def generate_opaque_token() -> str:
    """Generate a high-entropy URL-safe opaque token for refresh or CSRF cookies."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str, settings: Settings) -> str:
    """Compute a keyed HMAC-SHA256 digest of a refresh token for database storage."""
    return hmac.new(
        settings.TOKEN_HASH_SECRET.encode("utf-8"),
        token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def constant_time_equals(expected: str, provided: str) -> bool:
    """Compare two secret strings in constant time."""
    return hmac.compare_digest(expected.encode("utf-8"), provided.encode("utf-8"))


def create_access_token(*, user_id: UUID, session_id: UUID, settings: Settings) -> str:
    """Create a short-lived signed JWT access token."""
    now = datetime.now(tz=UTC)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    claims = {
        "sub": str(user_id),
        "sid": str(session_id),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "jti": str(uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    return jwt.encode(claims, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> AccessTokenPayload:
    """Validate and decode a signed JWT access token."""
    try:
        claims = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            issuer=settings.JWT_ISSUER,
            audience=settings.JWT_AUDIENCE,
            options={"require": ["sub", "sid", "iss", "aud", "exp", "iat", "jti"]},
        )
        user_id = UUID(str(claims["sub"]))
        session_id = UUID(str(claims["sid"]))
        jti = str(claims["jti"])
        expires_at = datetime.fromtimestamp(int(claims["exp"]), tz=UTC)
    except (PyJWTError, KeyError, ValueError, TypeError) as exc:
        raise AppException(
            "Authentication credentials are invalid or expired",
            status_code=status.HTTP_401_UNAUTHORIZED,
            code="invalid_token",
        ) from exc

    return AccessTokenPayload(
        user_id=user_id,
        session_id=session_id,
        jti=jti,
        expires_at=expires_at,
    )
