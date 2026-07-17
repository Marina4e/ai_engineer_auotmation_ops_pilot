from sqlalchemy import case as sql_case
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain.enums import CaseStatus
from app.domain.models import AutomationRun, Case, ToolCall


def dashboard_statistics(db: Session) -> dict[str, float | int]:
    total = db.scalar(select(func.count(Case.id))) or 0
    completed = (
        db.scalar(select(func.count(Case.id)).where(Case.status == CaseStatus.COMPLETED.value)) or 0
    )
    escalated = (
        db.scalar(
            select(func.count(Case.id)).where(Case.status == CaseStatus.ESCALATED_TO_HUMAN.value)
        )
        or 0
    )
    failed = (
        db.scalar(select(func.count(Case.id)).where(Case.status == CaseStatus.FAILED.value)) or 0
    )
    finished_runs = db.scalars(
        select(AutomationRun).where(AutomationRun.finished_at.is_not(None))
    ).all()
    average_seconds = (
        sum((run.finished_at - run.started_at).total_seconds() for run in finished_runs)
        / len(finished_runs)
        if finished_runs
        else 0
    )
    successful_actions = (
        db.scalar(select(func.sum(sql_case((ToolCall.status == "SUCCEEDED", 1), else_=0)))) or 0
    )
    total_actions = db.scalar(select(func.count(ToolCall.id))) or 0
    return {
        "total": total,
        "completed": completed,
        "automation_rate": round(completed / total * 100, 1) if total else 0,
        "escalated": escalated,
        "failed": failed,
        "successful_actions_rate": round(successful_actions / total_actions * 100, 1)
        if total_actions
        else 0,
        "average_seconds": round(average_seconds, 2),
    }
