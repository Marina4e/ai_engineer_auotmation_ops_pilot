"""Make the run idempotency index unique.

Revision ID: 20260717_0003
Revises: 20260717_0002
"""

from collections.abc import Sequence

from alembic import op

revision: str = "20260717_0003"
down_revision: str | None = "20260717_0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_index("ix_automation_runs_idempotency_key", table_name="automation_runs")
    op.create_index(
        "ix_automation_runs_idempotency_key",
        "automation_runs",
        ["idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_automation_runs_idempotency_key", table_name="automation_runs")
    op.create_index(
        "ix_automation_runs_idempotency_key",
        "automation_runs",
        ["idempotency_key"],
        unique=False,
    )
