from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.api import (
    routes_ai,
    routes_cases,
    routes_health,
    routes_knowledge,
    routes_runs,
    routes_statistics,
    routes_web,
)
from app.application.retrieval_service import seed_demo_knowledge
from app.infrastructure.database import SessionLocal, init_db
from app.infrastructure.settings import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    init_db()
    with SessionLocal() as db:
        seed_demo_knowledge(db, settings)
    yield


settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Human-in-the-loop AI automation hub for support operations",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
app.include_router(routes_health.router)
app.include_router(routes_ai.router)
app.include_router(routes_cases.router)
app.include_router(routes_runs.router)
app.include_router(routes_knowledge.router)
app.include_router(routes_statistics.router)
app.include_router(routes_web.router)
