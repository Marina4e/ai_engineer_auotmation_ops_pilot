"""Add manual handling tasks and client replies.

Revision ID: 20260717_0004
Revises: 20260717_0003
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "20260717_0004"
down_revision: str | None = "20260717_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "manual_tasks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("assigned_to", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_manual_tasks_case_id", "manual_tasks", ["case_id"])
    op.create_index("ix_manual_tasks_status", "manual_tasks", ["status"])
    op.create_table(
        "client_replies",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("author_type", sa.String(length=20), nullable=False),
        sa.Column("author_name", sa.String(length=120), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["case_id"], ["cases.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_client_replies_case_id", "client_replies", ["case_id"])
    op.create_index("ix_client_replies_status", "client_replies", ["status"])


def downgrade() -> None:
    op.drop_index("ix_client_replies_status", table_name="client_replies")
    op.drop_index("ix_client_replies_case_id", table_name="client_replies")
    op.drop_table("client_replies")
    op.drop_index("ix_manual_tasks_status", table_name="manual_tasks")
    op.drop_index("ix_manual_tasks_case_id", table_name="manual_tasks")
    op.drop_table("manual_tasks")
