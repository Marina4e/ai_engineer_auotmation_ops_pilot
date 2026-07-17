from app.application.workflow_service import WorkflowService
from app.infrastructure.database import SessionLocal
from app.infrastructure.settings import get_settings
from app.workers.celery_app import celery_app


def run_workflow(run_id: str) -> None:
    with SessionLocal() as db:
        WorkflowService(db, get_settings()).execute(run_id)


@celery_app.task(
    name="opspilot.run_workflow",
    autoretry_for=(ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=3,
)
def run_workflow_task(run_id: str) -> None:
    run_workflow(run_id)
