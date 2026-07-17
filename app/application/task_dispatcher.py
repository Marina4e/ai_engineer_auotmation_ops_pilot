from fastapi import BackgroundTasks

from app.infrastructure.settings import Settings
from app.workers.tasks import run_workflow, run_workflow_task


def dispatch_workflow(run_id: str, background_tasks: BackgroundTasks, settings: Settings) -> None:
    if settings.workflow_mode == "celery":
        run_workflow_task.delay(run_id)
    elif settings.workflow_mode == "background":
        background_tasks.add_task(run_workflow, run_id)
    else:
        run_workflow(run_id)
