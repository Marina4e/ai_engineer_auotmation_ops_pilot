from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

DEMO_ROOT = Path(__file__).resolve().parent
TERMINAL_STATUSES = {
    "WAITING_FOR_APPROVAL",
    "COMPLETED",
    "ESCALATED_TO_HUMAN",
    "FAILED",
}
MANUAL_DEMO = {
    "title": "Demo: manual account ownership review",
    "description": (
        "The customer cannot access the account, but the available documents do not confirm "
        "ownership. A human operator must verify the account before replying."
    ),
    "task": "Verify account ownership with the customer",
    "notes": "Request the approved identity evidence and record the verification result.",
    "reply": (
        "We need one additional ownership check before we can change the account. "
        "A support specialist will contact you with the approved verification steps."
    ),
}


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def upload_knowledge(client: httpx.Client) -> None:
    existing = {
        item["filename"]
        for item in client.get("/api/knowledge/documents").raise_for_status().json()
    }
    for path in sorted((DEMO_ROOT / "knowledge").glob("*.txt")):
        if path.name in existing:
            print(f"  SKIP knowledge: {path.name}")
            continue
        response = client.post(
            "/api/knowledge/documents",
            files={"file": (path.name, path.read_bytes(), "text/plain")},
        )
        response.raise_for_status()
        print(f"  ADD  knowledge: {path.name}")


def find_or_create_case(client: httpx.Client, scenario: dict[str, Any]) -> dict[str, Any]:
    cases = client.get("/api/cases", params={"limit": 500}).raise_for_status().json()
    for case in cases:
        if case["title"] == scenario["title"] and case["description"] == scenario["description"]:
            print(f"  REUSE case: {scenario['id']}")
            return case
    response = client.post(
        "/api/cases",
        json={"title": scenario["title"], "description": scenario["description"]},
    )
    response.raise_for_status()
    print(f"  ADD  case: {scenario['id']}")
    return response.json()


def ensure_manual_demo(client: httpx.Client) -> None:
    cases = client.get("/api/cases", params={"limit": 500}).raise_for_status().json()
    case = next(
        (
            item
            for item in cases
            if item["title"] == MANUAL_DEMO["title"]
            and item["description"] == MANUAL_DEMO["description"]
        ),
        None,
    )
    if case is None:
        case = (
            client.post(
                "/api/cases",
                json={"title": MANUAL_DEMO["title"], "description": MANUAL_DEMO["description"]},
            )
            .raise_for_status()
            .json()
        )
        print("  ADD  manual case")
    else:
        print("  REUSE manual case")

    page_url = f"/cases/{case['id']}/manual"
    page = client.get(page_url).raise_for_status().text
    if MANUAL_DEMO["task"] not in page:
        client.post(
            f"/cases/{case['id']}/manual/tasks",
            data={
                "title": MANUAL_DEMO["task"],
                "notes": MANUAL_DEMO["notes"],
                "assigned_to": "demo.operator",
            },
            follow_redirects=True,
        ).raise_for_status()
        print("  ADD  manual task")
    else:
        print("  SKIP manual task")

    page = client.get(page_url).raise_for_status().text
    if MANUAL_DEMO["reply"] not in page:
        client.post(
            f"/cases/{case['id']}/manual/replies",
            data={
                "content": MANUAL_DEMO["reply"],
                "author_name": "demo.operator",
                "action": "draft",
            },
            follow_redirects=True,
        ).raise_for_status()
        print("  ADD  client reply draft")
    else:
        print("  SKIP client reply draft")
    print(f"       Browser: {str(client.base_url).rstrip('/')}{page_url}")


def attach_demo_file(
    client: httpx.Client, case: dict[str, Any], scenario: dict[str, Any]
) -> dict[str, Any]:
    relative_path = scenario.get("attachment")
    if not relative_path or case.get("attachment_path"):
        return case
    path = (DEMO_ROOT / "inputs" / relative_path).resolve()
    response = client.post(
        f"/api/cases/{case['id']}/attachment",
        files={"file": (path.name, path.read_bytes(), "text/plain")},
    )
    response.raise_for_status()
    print(f"  ADD  attachment: {path.name}")
    return response.json()


def wait_for_run(client: httpx.Client, run_id: str, timeout: float) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while True:
        run = client.get(f"/api/runs/{run_id}").raise_for_status().json()
        if run["status"] in TERMINAL_STATUSES:
            return run
        if time.monotonic() >= deadline:
            raise TimeoutError(f"Run {run_id} did not finish within {timeout:.0f} seconds")
        time.sleep(0.25)


def start_run(
    client: httpx.Client, case_id: str, scenario_id: str, timeout: float
) -> dict[str, Any]:
    key = f"opspilot-demo:{scenario_id}:{case_id}"
    response = client.post(
        f"/api/cases/{case_id}/run",
        headers={"Idempotency-Key": key},
    )
    response.raise_for_status()
    accepted = response.json()
    reused = "reused" if accepted["reused"] else "started"
    print(f"  RUN  {reused}: {accepted['run_id']}")
    return wait_for_run(client, accepted["run_id"], timeout)


def compare_result(
    case: dict[str, Any], run: dict[str, Any], expected: dict[str, Any]
) -> list[str]:
    errors: list[str] = []
    classification = run.get("classification_data") or {}
    proposed_action = run.get("proposed_action") or {}
    draft_answer = run.get("draft_answer") or {}
    actual_values = {
        "category": case.get("category"),
        "priority": case.get("priority"),
        "language": case.get("language"),
        "status": run.get("status"),
        "requires_human": classification.get("requires_human"),
        "proposed_tool": proposed_action.get("tool_name"),
        "approval_count": len(run.get("approvals") or []),
        "tool_call_count": len(run.get("tool_calls") or []),
    }
    for key, actual in actual_values.items():
        if actual != expected[key]:
            errors.append(f"{key}: expected {expected[key]!r}, got {actual!r}")
    citation_count = len(draft_answer.get("citations") or [])
    if citation_count < expected["minimum_citations"]:
        errors.append(
            f"citations: expected at least {expected['minimum_citations']}, got {citation_count}"
        )
    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load and verify the browser-ready OpsPilot educational demo."
    )
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--timeout", type=float, default=30.0)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    scenarios = load_json(DEMO_ROOT / "inputs" / "demo_cases.json")
    expected_results = load_json(DEMO_ROOT / "expected" / "expected_results.json")
    failures = 0

    try:
        with httpx.Client(base_url=args.base_url.rstrip("/"), timeout=15.0) as client:
            health = client.get("/health")
            health.raise_for_status()
            print(
                "OpsPilot is ready: "
                f"provider={health.json()['llm_provider']}, "
                f"workflow={health.json()['workflow_mode']}"
            )
            print("\nKnowledge documents")
            upload_knowledge(client)

            print("\nDemo cases")
            for scenario in scenarios:
                case = find_or_create_case(client, scenario)
                case = attach_demo_file(client, case, scenario)
                run = start_run(client, case["id"], scenario["id"], args.timeout)
                case = client.get(f"/api/cases/{case['id']}").raise_for_status().json()
                errors = compare_result(case, run, expected_results[scenario["id"]])
                browser_url = f"{args.base_url.rstrip('/')}/cases/{case['id']}"
                if errors:
                    failures += 1
                    print(f"  FAIL {scenario['id']}")
                    for error in errors:
                        print(f"       - {error}")
                else:
                    print(f"  PASS {scenario['id']}")
                print(f"       Browser: {browser_url}")

            print("\nManual handling example")
            ensure_manual_demo(client)
    except (httpx.HTTPError, OSError, TimeoutError, KeyError, ValueError) as exc:
        print(f"\nDemo loader failed: {exc}", file=sys.stderr)
        return 1

    print(f"\nResult: {len(scenarios) - failures}/{len(scenarios)} scenarios passed")
    if failures:
        return 1
    print("Open the browser links above to inspect AI decisions and manual handling.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
