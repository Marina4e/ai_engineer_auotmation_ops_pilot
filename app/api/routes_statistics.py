from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas import StatisticsRead
from app.application.statistics_service import dashboard_statistics
from app.infrastructure.database import get_db

router = APIRouter(prefix="/api/statistics", tags=["statistics"])


@router.get("", response_model=StatisticsRead)
def statistics(db: Session = Depends(get_db)) -> StatisticsRead:
    return StatisticsRead.model_validate(dashboard_statistics(db))
