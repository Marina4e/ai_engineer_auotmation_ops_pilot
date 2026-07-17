from datetime import UTC, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.domain.enums import CaseStatus, ClientReplyStatus, ManualTaskStatus
from app.domain.models import Case, ClientReply, ManualTask


class ManualHandlingService:
    def __init__(self, db: Session):
        self.db = db

    def list_queue(self) -> list[Case]:
        return list(
            self.db.scalars(
                select(Case)
                .where(
                    or_(
                        Case.status == CaseStatus.ESCALATED_TO_HUMAN.value,
                        Case.status == CaseStatus.MANUAL_PROCESSING.value,
                        Case.manual_tasks.any(),
                        Case.client_replies.any(),
                    )
                )
                .options(
                    selectinload(Case.manual_tasks),
                    selectinload(Case.client_replies),
                )
                .order_by(Case.updated_at.desc())
            ).all()
        )

    def add_task(self, case_id: str, title: str, notes: str | None, assigned_to: str) -> ManualTask:
        case = self._case(case_id)
        task = ManualTask(
            case_id=case.id,
            title=title.strip(),
            notes=notes.strip() if notes and notes.strip() else None,
            assigned_to=assigned_to.strip(),
        )
        case.status = CaseStatus.MANUAL_PROCESSING.value
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task

    def complete_task(self, case_id: str, task_id: str) -> ManualTask:
        task = self._task(case_id, task_id)
        task.status = ManualTaskStatus.COMPLETED.value
        task.completed_at = datetime.now(UTC)
        self.db.commit()
        self.db.refresh(task)
        return task

    def delete_task(self, case_id: str, task_id: str) -> None:
        task = self._task(case_id, task_id)
        self.db.delete(task)
        self.db.commit()

    def create_reply(
        self,
        case_id: str,
        content: str,
        author_name: str,
        publish: bool,
    ) -> ClientReply:
        case = self._case(case_id)
        status = ClientReplyStatus.PUBLISHED if publish else ClientReplyStatus.DRAFT
        reply = ClientReply(
            case_id=case.id,
            content=content.strip(),
            author_type="HUMAN",
            author_name=author_name.strip(),
            status=status.value,
            published_at=datetime.now(UTC) if publish else None,
        )
        case.status = CaseStatus.COMPLETED.value if publish else CaseStatus.MANUAL_PROCESSING.value
        self.db.add(reply)
        self.db.commit()
        self.db.refresh(reply)
        return reply

    def publish_reply(self, case_id: str, reply_id: str) -> ClientReply:
        case = self._case(case_id)
        reply = self._reply(case_id, reply_id)
        reply.status = ClientReplyStatus.PUBLISHED.value
        reply.published_at = datetime.now(UTC)
        case.status = CaseStatus.COMPLETED.value
        self.db.commit()
        self.db.refresh(reply)
        return reply

    def delete_reply(self, case_id: str, reply_id: str) -> None:
        reply = self._reply(case_id, reply_id)
        if reply.status == ClientReplyStatus.PUBLISHED.value:
            raise ValueError("Published client replies cannot be deleted")
        self.db.delete(reply)
        self.db.commit()

    def _case(self, case_id: str) -> Case:
        case = self.db.get(Case, case_id)
        if not case:
            raise LookupError("Case not found")
        return case

    def _task(self, case_id: str, task_id: str) -> ManualTask:
        task = self.db.get(ManualTask, task_id)
        if not task or task.case_id != case_id:
            raise LookupError("Manual task not found")
        return task

    def _reply(self, case_id: str, reply_id: str) -> ClientReply:
        reply = self.db.get(ClientReply, reply_id)
        if not reply or reply.case_id != case_id:
            raise LookupError("Client reply not found")
        return reply
