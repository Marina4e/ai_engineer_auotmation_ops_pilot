from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.schemas import CaseCreate
from app.application.approval_service import ApprovalService
from app.application.attachment_service import AttachmentService
from app.application.case_service import CaseService
from app.application.retrieval_service import RetrievalService
from app.application.statistics_service import dashboard_statistics
from app.application.task_dispatcher import dispatch_workflow
from app.domain.models import AutomationRun, Case
from app.infrastructure.database import get_db
from app.infrastructure.settings import get_settings

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory="app/templates")
templates.env.policies["json.dumps_kwargs"] = {"sort_keys": True, "ensure_ascii": False}


def _case_with_runs(db: Session, case_id: str) -> Case | None:
    return db.scalar(
        select(Case)
        .where(Case.id == case_id)
        .options(
            selectinload(Case.runs).selectinload(AutomationRun.steps),
            selectinload(Case.runs).selectinload(AutomationRun.approvals),
            selectinload(Case.runs).selectinload(AutomationRun.tool_calls),
        )
    )


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "cases": CaseService(db).list(),
            "stats": dashboard_statistics(db),
            "page": "dashboard",
        },
    )


@router.get("/cases/new", response_class=HTMLResponse)
def new_case(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "new_case.html", {"page": "new"})


@router.post("/cases/new")
async def create_case_form(
    title: Annotated[str, Form(min_length=3, max_length=200)],
    description: Annotated[str, Form(min_length=5, max_length=10_000)],
    attachment: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    attachment_path = None
    attachment_text = None
    if attachment and attachment.filename:
        settings = get_settings()
        content = await attachment.read(settings.max_upload_bytes + 1)
        try:
            attachment_path, attachment_text = AttachmentService(settings).save(
                attachment.filename, content
            )
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    case = CaseService(db).create(
        CaseCreate(title=title, description=description), attachment_path, attachment_text
    )
    return RedirectResponse(f"/cases/{case.id}", status_code=303)


@router.get("/cases/{case_id}", response_class=HTMLResponse)
def case_detail(case_id: str, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    case = _case_with_runs(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    latest_run = case.runs[-1] if case.runs else None
    return templates.TemplateResponse(
        request,
        "case_detail.html",
        {"case": case, "run": latest_run, "page": "cases"},
    )


@router.post("/cases/{case_id}/run")
def run_case_form(
    case_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db)
) -> RedirectResponse:
    service = CaseService(db)
    case = service.get(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    run, reused = service.create_run(case)
    if not reused:
        dispatch_workflow(run.id, background_tasks, get_settings())
    return RedirectResponse(f"/cases/{case_id}", status_code=303)


@router.post("/runs/{run_id}/approve")
def approve_form(run_id: str, db: Session = Depends(get_db)) -> RedirectResponse:
    try:
        run = ApprovalService(db, get_settings()).approve(run_id, "demo.operator")
    except (LookupError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{run.case_id}", status_code=303)


@router.post("/runs/{run_id}/reject")
def reject_form(run_id: str, db: Session = Depends(get_db)) -> RedirectResponse:
    try:
        run = ApprovalService(db, get_settings()).reject(run_id, "demo.operator")
    except (LookupError, ValueError) as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{run.case_id}", status_code=303)


@router.get("/knowledge", response_class=HTMLResponse)
def knowledge(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "knowledge.html",
        {"documents": RetrievalService(db, get_settings()).list_documents(), "page": "knowledge"},
    )


@router.post("/knowledge/upload")
async def knowledge_upload(
    file: UploadFile = File(...), db: Session = Depends(get_db)
) -> RedirectResponse:
    settings = get_settings()
    content = await file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Document exceeds upload size limit")
    try:
        RetrievalService(db, settings).index_bytes(file.filename or "document.txt", content)
    except (ValueError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return RedirectResponse("/knowledge", status_code=303)


@router.get("/statistics", response_class=HTMLResponse)
def statistics(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "statistics.html",
        {"stats": dashboard_statistics(db), "page": "statistics"},
    )
