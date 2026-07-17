"""Store extracted case attachment text.

Revision ID: 20260717_0002
Revises: 20260717_0001
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260717_0002"
down_revision: str | None = "20260717_0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("cases", sa.Column("attachment_text", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("cases", "attachment_text")
