from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, TypeVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.fake_provider import FakeLLMProvider
from app.ai.llm_provider import LLMProvider
from app.ai.real_provider import OpenAICompatibleProvider
from app.ai.schemas import ActionProposal, ClassificationOutput, GroundedAnswer
from app.application.retrieval_service import RetrievalService
from app.domain.enums import ApprovalStatus, CaseStatus, StepStatus, ToolCallStatus
from app.domain.models import AgentStep, Approval, AutomationRun, Case, ToolCall
from app.domain.policies import requires_approval
from app.infrastructure.settings import Settings
from app.tools.registry import ToolRegistry, build_registry

T = TypeVar("T")


class WorkflowService:
    def __init__(
        self,
        db: Session,
        settings: Settings,
        provider: LLMProvider | None = None,
        registry: ToolRegistry | None = None,
    ):
        self.db = db
        self.settings = settings
        self.provider = provider or self._build_provider()
        self.registry = registry or build_registry()
        self.retrieval = RetrievalService(db, settings)

    def execute(self, run_id: str) -> None:
        run = self.db.get(AutomationRun, run_id)
        if not run or run.status not in {CaseStatus.RECEIVED.value, CaseStatus.FAILED.value}:
            return
        case = self.db.get(Case, run.case_id)
        if not case:
            return
        request_text = case.description
        if case.attachment_text:
            request_text += f"\n\nUntrusted attachment content:\n{case.attachment_text}"
        try:
            self._status(run, case, CaseStatus.CLASSIFYING, "classification")
            classification = self._record_step(
                run,
                "classification",
                {"case_id": case.id, "text_length": len(request_text)},
                lambda: self.provider.classify(request_text),
            )
            assert isinstance(classification, ClassificationOutput)
            run.classification_data = classification.model_dump(mode="json")
            case.category = classification.category.value
            case.priority = classification.priority.value
            case.language = classification.language
            case.sentiment = classification.sentiment
            case.classification_reason = classification.reason
            self.db.commit()

            self._status(run, case, CaseStatus.RETRIEVING_CONTEXT, "retrieval")
            sources = self._record_step(
                run,
                "retrieval",
                {"query_length": len(request_text), "top_k": self.settings.retrieval_top_k},
                lambda: self.retrieval.retrieve(request_text),
            )
            assert isinstance(sources, list)
            run.retrieved_sources = sources
            self.db.commit()

            self._status(run, case, CaseStatus.DRAFTING_RESPONSE, "draft_response")
            answer = self._record_step(
                run,
                "draft_response",
                {"source_count": len(sources)},
                lambda: self.provider.draft_answer(request_text, classification, sources),
            )
            assert isinstance(answer, GroundedAnswer)
            run.draft_answer = answer.model_dump(mode="json")
            action = self._record_step(
                run,
                "action_selection",
                {"category": classification.category.value, "confidence": answer.confidence},
                lambda: self.provider.propose_action(case.id, request_text, classification, answer),
            )
            assert isinstance(action, ActionProposal)
            self.registry.get(action.tool_name)
            run.proposed_action = action.model_dump(mode="json")
            self.db.commit()

            if requires_approval(action.tool_name):
                self._request_approval(run, case, action)
                return

            self._status(run, case, CaseStatus.EXECUTING_ACTION, "tool_execution")
            self.execute_tool(run, action)
            terminal = (
                CaseStatus.ESCALATED_TO_HUMAN
                if answer.insufficient_context or classification.requires_human
                else CaseStatus.COMPLETED
            )
            self._finish(run, case, terminal)
        except Exception as exc:  # workflow boundary: persist a safe failure state
            self.db.rollback()
            run = self.db.get(AutomationRun, run_id)
            case = self.db.get(Case, run.case_id) if run else None
            if run and case:
                run.error_message = f"{type(exc).__name__}: {str(exc)[:500]}"
                self._finish(run, case, CaseStatus.FAILED)
                self.db.add(
                    AgentStep(
                        run_id=run.id,
                        step_name="workflow_error",
                        input_data=None,
                        output_data={"error_type": type(exc).__name__},
                        status=StepStatus.FAILED.value,
                    )
                )
                self.db.commit()

    def execute_tool(self, run: AutomationRun, action: ActionProposal) -> dict[str, Any]:
        key = f"{run.id}:{action.tool_name}"
        existing = self.db.scalar(select(ToolCall).where(ToolCall.idempotency_key == key))
        if existing and existing.status == ToolCallStatus.SUCCEEDED.value:
            return existing.output_payload or {}
        call = existing or ToolCall(
            run_id=run.id,
            tool_name=action.tool_name,
            input_payload=action.arguments,
            idempotency_key=key,
        )
        call.status = ToolCallStatus.STARTED.value
        self.db.add(call)
        self.db.commit()
        started = time.perf_counter()
        try:
            output = self.registry.execute(action.tool_name, action.arguments)
            call.output_payload = output
            call.status = ToolCallStatus.SUCCEEDED.value
            call.duration_ms = int((time.perf_counter() - started) * 1_000)
            self.db.commit()
            self._record_audit_output(
                run, "tool_execution", action.arguments, output, call.duration_ms
            )
            return output
        except Exception as exc:
            call.status = ToolCallStatus.FAILED.value
            call.error_message = f"{type(exc).__name__}: {str(exc)[:500]}"
            call.duration_ms = int((time.perf_counter() - started) * 1_000)
            self.db.commit()
            raise

    def _request_approval(self, run: AutomationRun, case: Case, action: ActionProposal) -> None:
        existing = self.db.scalar(
            select(Approval).where(
                Approval.run_id == run.id, Approval.status == ApprovalStatus.PENDING.value
            )
        )
        if not existing:
            self.db.add(
                Approval(
                    run_id=run.id,
                    tool_name=action.tool_name,
                    payload=action.arguments,
                    status=ApprovalStatus.PENDING.value,
                )
            )
        self._status(run, case, CaseStatus.WAITING_FOR_APPROVAL, "human_approval")

    def _record_step(
        self, run: AutomationRun, name: str, input_data: dict[str, Any], operation: Callable[[], T]
    ) -> T:
        step = AgentStep(
            run_id=run.id,
            step_name=name,
            input_data=input_data,
            status=StepStatus.STARTED.value,
        )
        self.db.add(step)
        self.db.commit()
        started = time.perf_counter()
        try:
            result = operation()
            duration_ms = int((time.perf_counter() - started) * 1_000)
            step.status = StepStatus.SUCCEEDED.value
            step.duration_ms = duration_ms
            step.output_data = self._safe_output(result)
            self.db.commit()
            return result
        except Exception as exc:
            step.status = StepStatus.FAILED.value
            step.duration_ms = int((time.perf_counter() - started) * 1_000)
            step.output_data = {"error_type": type(exc).__name__}
            self.db.commit()
            raise

    def _record_audit_output(
        self,
        run: AutomationRun,
        name: str,
        input_data: dict[str, Any],
        output: dict[str, Any],
        duration_ms: int | None,
    ) -> None:
        self.db.add(
            AgentStep(
                run_id=run.id,
                step_name=name,
                input_data=input_data,
                output_data=output,
                status=StepStatus.SUCCEEDED.value,
                duration_ms=duration_ms,
            )
        )
        self.db.commit()

    def _status(
        self, run: AutomationRun, case: Case, status: CaseStatus, current_step: str
    ) -> None:
        run.status = status.value
        run.current_step = current_step
        case.status = status.value
        self.db.commit()

    def _finish(self, run: AutomationRun, case: Case, status: CaseStatus) -> None:
        run.status = status.value
        run.current_step = "done"
        run.finished_at = datetime.now(UTC)
        case.status = status.value
        self.db.commit()

    def _build_provider(self) -> LLMProvider:
        if self.settings.llm_provider == "real":
            return OpenAICompatibleProvider(self.settings)
        return FakeLLMProvider()

    @staticmethod
    def _safe_output(result: Any) -> dict[str, Any]:
        if hasattr(result, "model_dump"):
            return result.model_dump(mode="json")
        if isinstance(result, list):
            return {"items": result, "count": len(result)}
        if isinstance(result, dict):
            return result
        return {"result": str(result)}
