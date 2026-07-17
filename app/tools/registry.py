from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from app.ai.schemas import (
    AddTicketTagInput,
    AssignToTeamInput,
    CreateRefundRequestInput,
    CreateSupportTicketInput,
    NotifyOperatorInput,
    SendDraftReplyInput,
)
from app.domain.policies import requires_approval
from app.tools.mock_integrations import deterministic_result


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: type[BaseModel]
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    @property
    def requires_approval(self) -> bool:
        return requires_approval(self.name)


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, definition: ToolDefinition) -> None:
        if definition.name in self._tools:
            raise ValueError(f"Tool already registered: {definition.name}")
        self._tools[definition.name] = definition

    def get(self, name: str) -> ToolDefinition:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise ValueError(f"Tool is not allow-listed: {name}") from exc

    def execute(self, name: str, payload: dict[str, Any]) -> dict[str, Any]:
        definition = self.get(name)
        validated = definition.input_schema.model_validate(payload)
        return definition.handler(validated.model_dump(mode="json"))

    def descriptions(self) -> list[dict[str, Any]]:
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "requires_approval": tool.requires_approval,
                "schema": tool.input_schema.model_json_schema(),
            }
            for tool in self._tools.values()
        ]


def build_registry() -> ToolRegistry:
    registry = ToolRegistry()
    definitions = (
        ("create_support_ticket", "Create a mock CRM support ticket", CreateSupportTicketInput),
        ("add_ticket_tag", "Add an allow-listed tag to a case", AddTicketTagInput),
        (
            "notify_operator",
            "Notify an operator without changing customer data",
            NotifyOperatorInput,
        ),
        ("send_draft_reply", "Send a prepared reply to the requester", SendDraftReplyInput),
        (
            "create_refund_request",
            "Create a refund request for operator review",
            CreateRefundRequestInput,
        ),
        ("assign_to_team", "Route a case to an internal team", AssignToTeamInput),
    )
    for name, description, schema in definitions:
        registry.register(
            ToolDefinition(
                name=name,
                description=description,
                input_schema=schema,
                handler=lambda payload, tool_name=name: deterministic_result(tool_name, payload),
            )
        )
    return registry
