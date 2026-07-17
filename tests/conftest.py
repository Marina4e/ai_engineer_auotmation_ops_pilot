import os
from collections.abc import Generator

os.environ["OPSPILOT_DATABASE_URL"] = "sqlite:///./data/test_opspilot.db"
os.environ["OPSPILOT_WORKFLOW_MODE"] = "inline"
os.environ["OPSPILOT_LLM_PROVIDER"] = "fake"
os.environ["OPSPILOT_SEED_DEMO_KNOWLEDGE"] = "true"

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.database import Base, engine
from app.main import app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
