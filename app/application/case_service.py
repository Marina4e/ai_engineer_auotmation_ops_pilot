from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas import CaseCreate
from app.domain.enums import CaseStatus
from app.domain.models import AutomationRun, Case


class CaseService:
    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        payload: CaseCreate,
        attachment_path: str | None = None,
        attachment_text: str | None = None,
    ) -> Case:
        case = Case(
            title=payload.title.strip(),
            description=payload.description.strip(),
            attachment_path=attachment_path,
            attachment_text=attachment_text,
            category=payload.category,
        )
        self.db.add(case)
        self.db.commit()
        self.db.refresh(case)
        return case

    def attach(self, case: Case, attachment_path: str, attachment_text: str) -> Case:
        case.attachment_path = attachment_path
        case.attachment_text = attachment_text
        self.db.commit()
        self.db.refresh(case)
        return case

    def list(self, limit: int = 100) -> list[Case]:
        return list(
            self.db.scalars(select(Case).order_by(Case.created_at.desc()).limit(limit)).all()
        )

    def get(self, case_id: str) -> Case | None:
        return self.db.get(Case, case_id)

    def delete(self, case_id: str) -> bool:
        case = self.get(case_id)
        if not case:
            return False
        self.db.delete(case)
        self.db.commit()
        return True

    def create_run(
        self, case: Case, idempotency_key: str | None = None
    ) -> tuple[AutomationRun, bool]:
        key = idempotency_key or f"case:{case.id}:run:{uuid4()}"
        existing = self.db.scalar(select(AutomationRun).where(AutomationRun.idempotency_key == key))
        if existing:
            if existing.case_id != case.id:
                raise ValueError("Idempotency key is already associated with another case")
            return existing, True
        run = AutomationRun(
            case_id=case.id,
            status=CaseStatus.RECEIVED.value,
            current_step="queued",
            idempotency_key=key,
        )
        case.status = CaseStatus.RECEIVED.value
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run, False
