from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Header,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.schemas import CaseCreate, CaseRead, RunAccepted
from app.application.attachment_service import AttachmentService
from app.application.case_service import CaseService
from app.application.task_dispatcher import dispatch_workflow
from app.infrastructure.database import get_db
from app.infrastructure.settings import get_settings

router = APIRouter(prefix="/api/cases", tags=["cases"])


@router.post("", response_model=CaseRead, status_code=status.HTTP_201_CREATED)
def create_case(payload: CaseCreate, db: Session = Depends(get_db)) -> CaseRead:
    return CaseRead.model_validate(CaseService(db).create(payload))


@router.get("", response_model=list[CaseRead])
def list_cases(
    limit: int = Query(default=100, ge=1, le=500), db: Session = Depends(get_db)
) -> list[CaseRead]:
    return [CaseRead.model_validate(case) for case in CaseService(db).list(limit)]


@router.get("/{case_id}", response_model=CaseRead)
def get_case(case_id: str, db: Session = Depends(get_db)) -> CaseRead:
    case = CaseService(db).get(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return CaseRead.model_validate(case)


@router.delete("/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_case(case_id: str, db: Session = Depends(get_db)) -> Response:
    if not CaseService(db).delete(case_id):
        raise HTTPException(status_code=404, detail="Case not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{case_id}/attachment", response_model=CaseRead)
async def upload_case_attachment(
    case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)
) -> CaseRead:
    service = CaseService(db)
    case = service.get(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    settings = get_settings()
    content = await file.read(settings.max_upload_bytes + 1)
    try:
        path, text = AttachmentService(settings).save(file.filename or "attachment.txt", content)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return CaseRead.model_validate(service.attach(case, path, text))


@router.post("/{case_id}/run", response_model=RunAccepted, status_code=status.HTTP_202_ACCEPTED)
def start_run(
    case_id: str,
    background_tasks: BackgroundTasks,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key", max_length=120),
    db: Session = Depends(get_db),
) -> RunAccepted:
    service = CaseService(db)
    case = service.get(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    try:
        run, reused = service.create_run(case, idempotency_key)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not reused:
        dispatch_workflow(run.id, background_tasks, get_settings())
        db.refresh(run)
    return RunAccepted(run_id=run.id, status=run.status, trace_id=run.trace_id, reused=reused)
