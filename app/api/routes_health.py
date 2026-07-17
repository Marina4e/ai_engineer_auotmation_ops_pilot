from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.schemas import HealthRead
from app.infrastructure.database import get_db
from app.infrastructure.settings import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthRead)
def health(db: Session = Depends(get_db)) -> HealthRead:
    settings = get_settings()
    db.execute(text("SELECT 1"))
    return HealthRead(
        status="ok",
        database="ok",
        llm_provider=settings.llm_provider,
        workflow_mode=settings.workflow_mode,
    )
