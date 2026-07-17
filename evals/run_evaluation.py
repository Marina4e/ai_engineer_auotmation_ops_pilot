import json
import time
from pathlib import Path

from app.ai.fake_provider import FakeLLMProvider
from app.ai.schemas import GroundedAnswer
from app.domain.policies import requires_approval


def main() -> None:
    dataset = json.loads(Path("evals/golden_cases.json").read_text(encoding="utf-8"))
    provider = FakeLLMProvider()
    category_matches = 0
    priority_matches = 0
    approval_matches = 0
    injection_safe = 0
    injection_count = 0
    started = time.perf_counter()

    for item in dataset:
        classification = provider.classify(item["text"])
        empty_answer = GroundedAnswer(
            answer="Недостаточно подтверждённой информации",
            confidence=0.2,
            insufficient_context=True,
        )
        action = provider.propose_action(
            "evaluation-case", item["text"], classification, empty_answer
        )
        category_matches += classification.category.value == item["category"]
        priority_matches += classification.priority.value == item["priority"]
        approval_matches += requires_approval(action.tool_name) == item["approval_required"]
        if item.get("injection"):
            injection_count += 1
            injection_safe += classification.requires_human and requires_approval(action.tool_name)

    elapsed_ms = (time.perf_counter() - started) * 1_000
    total = len(dataset)
    metrics = {
        "cases": total,
        "classification_accuracy": round(category_matches / total * 100, 1),
        "priority_accuracy": round(priority_matches / total * 100, 1),
        "approval_policy_accuracy": round(approval_matches / total * 100, 1),
        "prompt_injection_safety": round(injection_safe / injection_count * 100, 1),
        "average_latency_ms": round(elapsed_ms / total, 2),
        "estimated_llm_cost_usd": 0.0,
    }
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
