from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.domain.enums import Category, Priority


class ClassificationOutput(BaseModel):
    category: Category
    priority: Priority
    language: Literal["uk", "en", "other"]
    sentiment: Literal["positive", "neutral", "negative"]
    requires_human: bool
    reason: str = Field(min_length=5, max_length=500)


class Citation(BaseModel):
    document: str
    chunk: int = Field(ge=0)
    score: float = Field(ge=0, le=1)


class GroundedAnswer(BaseModel):
    answer: str = Field(min_length=3, max_length=4_000)
    citations: list[Citation] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)
    insufficient_context: bool = False

    @field_validator("citations")
    @classmethod
    def citations_must_be_unique(cls, value: list[Citation]) -> list[Citation]:
        keys = [(item.document, item.chunk) for item in value]
        if len(keys) != len(set(keys)):
            raise ValueError("citations must be unique")
        return value


class DocumentAnswer(BaseModel):
    status: Literal["READY", "NOT_CONNECTED", "UNAVAILABLE", "NO_CONTEXT"]
    provider: Literal["demo", "configured"]
    model: str
    message: str
    answer: str | None = None
    citations: list[Citation] = Field(default_factory=list)
    confidence: float | None = Field(default=None, ge=0, le=1)


class ActionProposal(BaseModel):
    tool_name: Literal[
        "create_support_ticket",
        "add_ticket_tag",
        "notify_operator",
        "send_draft_reply",
        "create_refund_request",
        "assign_to_team",
    ]
    arguments: dict[str, Any]
    reason: str = Field(min_length=5, max_length=500)


class CreateSupportTicketInput(BaseModel):
    case_id: str
    summary: str = Field(min_length=3, max_length=500)


class AddTicketTagInput(BaseModel):
    case_id: str
    tag: str = Field(pattern=r"^[a-z0-9_-]{2,40}$")


class NotifyOperatorInput(BaseModel):
    case_id: str
    message: str = Field(min_length=3, max_length=1_000)


class SendDraftReplyInput(BaseModel):
    case_id: str
    reply: str = Field(min_length=3, max_length=4_000)


class CreateRefundRequestInput(BaseModel):
    case_id: str
    reason: str = Field(min_length=5, max_length=1_000)
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class AssignToTeamInput(BaseModel):
    case_id: str
    team: Literal["billing", "support", "security", "accounts", "general"]
