"""Initial database migration foundation.

Revision ID: 0001_initial_foundation
Revises:
Create Date: 2026-12-05 00:00:00
"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "0001_initial_foundation"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Establish baseline Alembic migration history without business tables."""


def downgrade() -> None:
    """Revert baseline Alembic migration history."""
