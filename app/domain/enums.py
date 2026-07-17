from enum import StrEnum


class CaseStatus(StrEnum):
    RECEIVED = "RECEIVED"
    CLASSIFYING = "CLASSIFYING"
    RETRIEVING_CONTEXT = "RETRIEVING_CONTEXT"
    DRAFTING_RESPONSE = "DRAFTING_RESPONSE"
    WAITING_FOR_APPROVAL = "WAITING_FOR_APPROVAL"
    EXECUTING_ACTION = "EXECUTING_ACTION"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    ESCALATED_TO_HUMAN = "ESCALATED_TO_HUMAN"
    MANUAL_PROCESSING = "MANUAL_PROCESSING"


class Category(StrEnum):
    BILLING = "billing"
    TECHNICAL_SUPPORT = "technical_support"
    ACCOUNT = "account"
    SECURITY = "security"
    GENERAL = "general"
    UNKNOWN = "unknown"


class Priority(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class StepStatus(StrEnum):
    STARTED = "STARTED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ApprovalStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class ToolCallStatus(StrEnum):
    STARTED = "STARTED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"


class ManualTaskStatus(StrEnum):
    OPEN = "OPEN"
    COMPLETED = "COMPLETED"


class ClientReplyStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
