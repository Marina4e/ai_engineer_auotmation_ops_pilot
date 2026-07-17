from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.schemas import CaseCreate
from app.application.ai_lab_service import AILabService
from app.application.approval_service import ApprovalService
from app.application.attachment_service import AttachmentService
from app.application.case_service import CaseService
from app.application.manual_handling_service import ManualHandlingService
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
            selectinload(Case.manual_tasks),
            selectinload(Case.client_replies),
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


@router.post("/cases/{case_id}/delete")
def delete_case_form(case_id: str, db: Session = Depends(get_db)) -> RedirectResponse:
    if not CaseService(db).delete(case_id):
        raise HTTPException(status_code=404, detail="Case not found")
    return RedirectResponse("/", status_code=303)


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


@router.get("/manual", response_class=HTMLResponse)
def manual_queue(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "manual_queue.html",
        {"cases": ManualHandlingService(db).list_queue(), "page": "manual"},
    )


@router.get("/cases/{case_id}/manual", response_class=HTMLResponse)
def manual_case(case_id: str, request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    case = _case_with_runs(db, case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return templates.TemplateResponse(
        request,
        "manual_case.html",
        {"case": case, "run": case.runs[-1] if case.runs else None, "page": "manual"},
    )


@router.post("/cases/{case_id}/manual/tasks")
def add_manual_task(
    case_id: str,
    title: Annotated[str, Form(min_length=3, max_length=200)],
    notes: Annotated[str | None, Form(max_length=2_000)] = None,
    assigned_to: Annotated[str, Form(min_length=2, max_length=120)] = "demo.operator",
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        ManualHandlingService(db).add_task(case_id, title, notes, assigned_to)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{case_id}/manual", status_code=303)


@router.post("/cases/{case_id}/manual/tasks/{task_id}/complete")
def complete_manual_task(
    case_id: str, task_id: str, db: Session = Depends(get_db)
) -> RedirectResponse:
    try:
        ManualHandlingService(db).complete_task(case_id, task_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{case_id}/manual", status_code=303)


@router.post("/cases/{case_id}/manual/tasks/{task_id}/delete")
def delete_manual_task(
    case_id: str, task_id: str, db: Session = Depends(get_db)
) -> RedirectResponse:
    try:
        ManualHandlingService(db).delete_task(case_id, task_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{case_id}/manual", status_code=303)


@router.post("/cases/{case_id}/manual/replies")
def create_manual_reply(
    case_id: str,
    content: Annotated[str, Form(min_length=3, max_length=4_000)],
    author_name: Annotated[str, Form(min_length=2, max_length=120)],
    action: Annotated[str, Form(pattern="^(draft|publish)$")],
    db: Session = Depends(get_db),
) -> RedirectResponse:
    try:
        ManualHandlingService(db).create_reply(
            case_id, content, author_name, publish=action == "publish"
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{case_id}/manual", status_code=303)


@router.post("/cases/{case_id}/manual/replies/{reply_id}/publish")
def publish_manual_reply(
    case_id: str, reply_id: str, db: Session = Depends(get_db)
) -> RedirectResponse:
    try:
        ManualHandlingService(db).publish_reply(case_id, reply_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{case_id}/manual", status_code=303)


@router.post("/cases/{case_id}/manual/replies/{reply_id}/delete")
def delete_manual_reply(
    case_id: str, reply_id: str, db: Session = Depends(get_db)
) -> RedirectResponse:
    try:
        ManualHandlingService(db).delete_reply(case_id, reply_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return RedirectResponse(f"/cases/{case_id}/manual", status_code=303)


@router.get("/knowledge", response_class=HTMLResponse)
def knowledge(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "knowledge.html",
        {"documents": RetrievalService(db, get_settings()).list_documents(), "page": "knowledge"},
    )


@router.get("/ai-lab", response_class=HTMLResponse)
def ai_lab(
    request: Request,
    document_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    settings = get_settings()
    service = AILabService(db, settings)
    documents = service.retrieval.list_documents()
    document_examples = {
        document.id: service.example_question(document.filename) for document in documents
    }
    return templates.TemplateResponse(
        request,
        "ai_lab.html",
        {
            "documents": documents,
            "document_examples": document_examples,
            "selected_document_id": document_id,
            "selected_provider": "demo",
            "question": document_examples.get(document_id, ""),
            "result": None,
            "settings": settings,
            "configured_available": service.configured_available,
            "page": "ai_lab",
        },
    )


@router.post("/ai-lab", response_class=HTMLResponse)
def ask_ai_lab(
    request: Request,
    document_id: Annotated[str, Form()],
    provider_mode: Annotated[str, Form(pattern="^(demo|configured)$")],
    question: Annotated[str, Form(min_length=3, max_length=4_000)],
    db: Session = Depends(get_db),
) -> HTMLResponse:
    settings = get_settings()
    service = AILabService(db, settings)
    try:
        result = service.answer(document_id, question, provider_mode)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    documents = service.retrieval.list_documents()
    return templates.TemplateResponse(
        request,
        "ai_lab.html",
        {
            "documents": documents,
            "document_examples": {
                document.id: service.example_question(document.filename) for document in documents
            },
            "selected_document_id": document_id,
            "selected_provider": provider_mode,
            "question": question,
            "result": result,
            "settings": settings,
            "configured_available": service.configured_available,
            "page": "ai_lab",
        },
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


@router.post("/knowledge/documents/{document_id}/delete")
def knowledge_delete(document_id: str, db: Session = Depends(get_db)) -> RedirectResponse:
    if not RetrievalService(db, get_settings()).delete_document(document_id):
        raise HTTPException(status_code=404, detail="Knowledge document not found")
    return RedirectResponse("/knowledge", status_code=303)


@router.get("/statistics", response_class=HTMLResponse)
def statistics(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "statistics.html",
        {"stats": dashboard_statistics(db), "page": "statistics"},
    )
