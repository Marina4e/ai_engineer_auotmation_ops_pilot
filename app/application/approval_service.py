from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.schemas import ActionProposal
from app.application.workflow_service import WorkflowService
from app.domain.enums import ApprovalStatus, CaseStatus, StepStatus
from app.domain.models import AgentStep, Approval, AutomationRun, Case
from app.infrastructure.settings import Settings


class ApprovalService:
    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings

    def approve(self, run_id: str, operator: str) -> AutomationRun:
        run, case, approval = self._pending(run_id)
        approval.status = ApprovalStatus.APPROVED.value
        approval.approved_by = operator
        approval.resolved_at = datetime.now(UTC)
        run.status = CaseStatus.EXECUTING_ACTION.value
        run.current_step = "approved_tool_execution"
        case.status = CaseStatus.EXECUTING_ACTION.value
        self.db.commit()

        action = ActionProposal(
            tool_name=approval.tool_name,
            arguments=approval.payload,
            reason="Approved by operator",
        )
        WorkflowService(self.db, self.settings).execute_tool(run, action)
        run.status = CaseStatus.COMPLETED.value
        run.current_step = "done"
        run.finished_at = datetime.now(UTC)
        case.status = CaseStatus.COMPLETED.value
        self.db.add(
            AgentStep(
                run_id=run.id,
                step_name="human_approval",
                input_data={"operator": operator},
                output_data={"decision": "approved", "tool_name": approval.tool_name},
                status=StepStatus.SUCCEEDED.value,
            )
        )
        self.db.commit()
        return run

    def reject(self, run_id: str, operator: str) -> AutomationRun:
        run, case, approval = self._pending(run_id)
        approval.status = ApprovalStatus.REJECTED.value
        approval.approved_by = operator
        approval.resolved_at = datetime.now(UTC)
        run.status = CaseStatus.ESCALATED_TO_HUMAN.value
        run.current_step = "manual_handling"
        run.finished_at = datetime.now(UTC)
        case.status = CaseStatus.ESCALATED_TO_HUMAN.value
        self.db.add(
            AgentStep(
                run_id=run.id,
                step_name="human_approval",
                input_data={"operator": operator},
                output_data={"decision": "rejected", "tool_name": approval.tool_name},
                status=StepStatus.SUCCEEDED.value,
            )
        )
        self.db.commit()
        return run

    def _pending(self, run_id: str) -> tuple[AutomationRun, Case, Approval]:
        run = self.db.get(AutomationRun, run_id)
        if not run:
            raise LookupError("Automation run not found")
        case = self.db.get(Case, run.case_id)
        approval = self.db.scalar(
            select(Approval).where(
                Approval.run_id == run_id, Approval.status == ApprovalStatus.PENDING.value
            )
        )
        if not case or not approval:
            raise ValueError("Run has no pending approval")
        return run, case, approval
