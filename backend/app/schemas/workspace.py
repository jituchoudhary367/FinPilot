"""Workspace, membership, and ownership transfer schemas."""

import re
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.permissions import WorkspaceRole
from app.core.security import normalize_email

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned


class WorkspaceCreateRequest(BaseModel):
    """Create a new workspace owned by the authenticated user."""

    name: str = Field(min_length=2, max_length=120)
    slug: str | None = Field(default=None, min_length=3, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Workspace name must be at least 2 characters")
        return cleaned

    @field_validator("slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().lower()
        if not _SLUG_RE.match(cleaned) or len(cleaned) < 3:
            raise ValueError(
                "Slug must be at least 3 characters of lowercase letters, digits, and hyphens"
            )
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    def resolved_slug(self) -> str:
        """Return explicit slug or a normalized slug derived from the workspace name."""
        if self.slug:
            return self.slug
        generated = _slugify(self.name)
        if len(generated) < 3:
            raise ValueError("Workspace name cannot produce a valid slug; provide slug explicitly")
        return generated


class WorkspaceUpdateRequest(BaseModel):
    """Update workspace metadata."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=1000)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Workspace name must be at least 2 characters")
        return cleaned

    @field_validator("description")
    @classmethod
    def clean_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class WorkspaceResponse(BaseModel):
    """Workspace representation with the caller's effective role and permissions."""

    id: UUID
    name: str
    slug: str
    description: str | None
    owner_id: UUID
    status: str
    current_user_role: WorkspaceRole
    permissions: list[str]
    created_at: datetime
    updated_at: datetime


class WorkspaceMemberAddRequest(BaseModel):
    """Add an existing registered user to a workspace."""

    email: EmailStr
    role: WorkspaceRole = WorkspaceRole.MEMBER

    @field_validator("email")
    @classmethod
    def normalize_email_field(cls, value: EmailStr) -> str:
        return normalize_email(str(value))


class WorkspaceMemberRoleUpdateRequest(BaseModel):
    """Change an existing workspace member's role."""

    role: WorkspaceRole


class WorkspaceMemberResponse(BaseModel):
    """Workspace member summary."""

    id: UUID
    workspace_id: UUID
    user_id: UUID
    full_name: str
    email: str
    role: WorkspaceRole
    status: str
    joined_at: datetime


class OwnershipTransferRequest(BaseModel):
    """Transfer workspace ownership to an existing active member."""

    new_owner_user_id: UUID
