from typing import Any
from uuid import NAMESPACE_URL, uuid5


def deterministic_result(tool_name: str, payload: dict[str, Any]) -> dict[str, Any]:
    reference = uuid5(NAMESPACE_URL, f"opspilot:{tool_name}:{sorted(payload.items())}")
    return {
        "ok": True,
        "provider": "mock",
        "external_id": f"mock-{tool_name}-{str(reference)[:8]}",
        "message": f"{tool_name} was executed by the mock integration",
    }
