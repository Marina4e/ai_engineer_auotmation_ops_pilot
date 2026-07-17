from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.schemas import AgentStepRead, ApprovalDecision, RunRead
from app.application.approval_service import ApprovalService
from app.domain.models import AutomationRun
from app.infrastructure.database import get_db
from app.infrastructure.settings import get_settings

router = APIRouter(prefix="/api/runs", tags=["automation runs"])


def _load_run(db: Session, run_id: str) -> AutomationRun | None:
    return db.scalar(
        select(AutomationRun)
        .where(AutomationRun.id == run_id)
        .options(
            selectinload(AutomationRun.steps),
            selectinload(AutomationRun.approvals),
            selectinload(AutomationRun.tool_calls),
        )
    )


@router.get("/{run_id}", response_model=RunRead)
def get_run(run_id: str, db: Session = Depends(get_db)) -> RunRead:
    run = _load_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Automation run not found")
    return RunRead.model_validate(run)


@router.get("/{run_id}/steps", response_model=list[AgentStepRead])
def get_steps(run_id: str, db: Session = Depends(get_db)) -> list[AgentStepRead]:
    run = _load_run(db, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Automation run not found")
    return [AgentStepRead.model_validate(step) for step in run.steps]


@router.post("/{run_id}/approve", response_model=RunRead)
def approve_run(run_id: str, decision: ApprovalDecision, db: Session = Depends(get_db)) -> RunRead:
    try:
        ApprovalService(db, get_settings()).approve(run_id, decision.operator)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    run = _load_run(db, run_id)
    assert run is not None
    return RunRead.model_validate(run)


@router.post("/{run_id}/reject", response_model=RunRead)
def reject_run(run_id: str, decision: ApprovalDecision, db: Session = Depends(get_db)) -> RunRead:
    try:
        ApprovalService(db, get_settings()).reject(run_id, decision.operator)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    run = _load_run(db, run_id)
    assert run is not None
    return RunRead.model_validate(run)
