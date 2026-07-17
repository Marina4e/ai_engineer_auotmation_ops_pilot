from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import AILabAnswerRead, AILabAsk
from app.application.ai_lab_service import AILabService
from app.infrastructure.database import get_db
from app.infrastructure.settings import get_settings

router = APIRouter(prefix="/api/ai", tags=["AI Lab"])


@router.post("/ask", response_model=AILabAnswerRead)
def ask_document(payload: AILabAsk, db: Session = Depends(get_db)) -> AILabAnswerRead:
    try:
        result = AILabService(db, get_settings()).answer(
            payload.document_id, payload.question, payload.provider_mode
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return AILabAnswerRead.model_validate(result.model_dump())
