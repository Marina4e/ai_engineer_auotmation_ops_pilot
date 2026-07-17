from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.ai.schemas import Citation


class CaseCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=10_000)
    category: str | None = Field(default=None, max_length=50)


class CaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    description: str
    attachment_path: str | None
    category: str | None
    priority: str | None
    language: str | None
    sentiment: str | None
    status: str
    classification_reason: str | None
    created_at: datetime
    updated_at: datetime


class AgentStepRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    step_name: str
    input_data: dict[str, Any] | None
    output_data: dict[str, Any] | None
    status: str
    duration_ms: int | None
    created_at: datetime


class ApprovalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tool_name: str
    payload: dict[str, Any]
    status: str
    approved_by: str | None
    created_at: datetime
    resolved_at: datetime | None


class ToolCallRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    tool_name: str
    input_payload: dict[str, Any]
    output_payload: dict[str, Any] | None
    status: str
    error_message: str | None
    duration_ms: int | None
    created_at: datetime


class RunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    status: str
    current_step: str | None
    started_at: datetime
    finished_at: datetime | None
    error_message: str | None
    total_tokens: int
    estimated_cost: float
    trace_id: str
    classification_data: dict[str, Any] | None
    retrieved_sources: list[dict[str, Any]] | None
    draft_answer: dict[str, Any] | None
    proposed_action: dict[str, Any] | None
    steps: list[AgentStepRead] = Field(default_factory=list)
    approvals: list[ApprovalRead] = Field(default_factory=list)
    tool_calls: list[ToolCallRead] = Field(default_factory=list)


class RunAccepted(BaseModel):
    run_id: str
    status: str
    trace_id: str
    reused: bool = False


class ApprovalDecision(BaseModel):
    operator: str = Field(default="demo.operator", min_length=2, max_length=120)


class KnowledgeDocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    source_type: str
    status: str
    created_at: datetime
    indexed_at: datetime | None
    chunk_count: int = 0


class HealthRead(BaseModel):
    status: str
    database: str
    llm_provider: str
    workflow_mode: str


class StatisticsRead(BaseModel):
    total: int
    completed: int
    automation_rate: float
    escalated: int
    failed: int
    successful_actions_rate: float
    average_seconds: float


class AILabAsk(BaseModel):
    document_id: str
    question: str = Field(min_length=3, max_length=4_000)
    provider_mode: str = Field(default="demo", pattern="^(demo|configured)$")


class AILabAnswerRead(BaseModel):
    status: str
    provider: str
    model: str
    message: str
    answer: str | None
    citations: list[Citation]
    confidence: float | None
