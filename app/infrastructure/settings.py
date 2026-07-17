from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="OPSPILOT_",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "OpsPilot"
    environment: str = "development"
    database_url: str = "sqlite:///./data/opspilot.db"
    redis_url: str = "redis://localhost:6379/0"
    workflow_mode: str = Field(default="background", pattern="^(inline|background|celery)$")
    llm_provider: str = Field(default="fake", pattern="^(fake|real)$")
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4.1-mini"
    llm_api_key: SecretStr | None = None
    llm_timeout_seconds: float = 30.0
    max_upload_bytes: int = 5 * 1024 * 1024
    upload_dir: Path = Path("data/uploads")
    seed_demo_knowledge: bool = True
    retrieval_top_k: int = 3
    retrieval_min_score: float = 0.05
    max_case_length: int = 10_000


@lru_cache
def get_settings() -> Settings:
    return Settings()
