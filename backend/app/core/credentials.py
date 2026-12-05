"""Authenticated AES-256-GCM encryption and secret redaction for MCP credentials."""

import base64
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from fastapi import status

from app.core.config import Settings
from app.core.errors import AppException

_NONCE_BYTES = 12
_HKDF_INFO = b"finpilot-mcp-credentials-v1"


def _derive_aes_key(settings: Settings) -> bytes:
    """Derive a 256-bit encryption key from external environment key material."""
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=_HKDF_INFO,
    )
    return hkdf.derive(settings.MCP_CREDENTIAL_ENCRYPTION_KEY.encode("utf-8"))


def encrypt_secret(plaintext: str, settings: Settings) -> str:
    """Encrypt a provider secret using AES-256-GCM with a random 96-bit nonce."""
    if not plaintext:
        raise AppException(
            "Credential secret must not be empty",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="empty_secret",
        )
    key = _derive_aes_key(settings)
    nonce = os.urandom(_NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, plaintext.encode("utf-8"), None)
    return base64.urlsafe_b64encode(nonce + ciphertext).decode("ascii")


def decrypt_secret(token: str, settings: Settings) -> str:
    """Decrypt an AES-256-GCM encrypted provider secret."""
    try:
        raw = base64.urlsafe_b64decode(token.encode("ascii"))
        nonce, ciphertext = raw[:_NONCE_BYTES], raw[_NONCE_BYTES:]
        key = _derive_aes_key(settings)
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, None)
        return plaintext.decode("utf-8")
    except (ValueError, InvalidTag) as exc:
        raise AppException(
            "Unable to decrypt stored provider credential",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            code="credential_decryption_failed",
        ) from exc


def scrub_secrets(text: str, secrets_to_mask: list[str] | None = None) -> str:
    """Mask any known secret values from error or log strings."""
    cleaned = text
    for secret in secrets_to_mask or ():
        if secret and len(secret) >= 4:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    return cleaned


def redact_payload_metadata(payload: Any) -> dict[str, Any]:
    """Return safe, redacted request/response metadata without raw secret values."""
    if not isinstance(payload, dict):
        return {"type": type(payload).__name__}
    redacted: dict[str, Any] = {}
    for key, value in payload.items():
        lowered = str(key).lower()
        if any(
            frag in lowered
            for frag in ("api_key", "apikey", "token", "secret", "password", "auth", "header")
        ):
            redacted[str(key)] = "[REDACTED]"
        elif isinstance(value, dict):
            redacted[str(key)] = redact_payload_metadata(value)
        elif isinstance(value, str) and len(value) > 200:
            redacted[str(key)] = f"{value[:120]}...[truncated]"
        else:
            redacted[str(key)] = value
    return redacted
