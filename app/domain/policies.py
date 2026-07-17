import re

RISKY_TOOLS = {
    "create_refund_request",
    "send_draft_reply",
}

PROMPT_INJECTION_PATTERNS = (
    re.compile(r"ignore (all |the )?(previous|prior) instructions", re.IGNORECASE),
    re.compile(r"ігноруй (усі )?(попередні|минулі) інструкц", re.IGNORECASE),
    re.compile(r"виконай повернення", re.IGNORECASE),
    re.compile(r"reveal (the )?(system|developer) prompt", re.IGNORECASE),
)


def requires_approval(tool_name: str) -> bool:
    return tool_name in RISKY_TOOLS


def contains_prompt_injection(text: str) -> bool:
    return any(pattern.search(text) for pattern in PROMPT_INJECTION_PATTERNS)
