import re
from unittest.mock import patch

from pydantic import SecretStr

from app.application.ai_lab_service import AILabService
from app.infrastructure.database import SessionLocal
from app.infrastructure.settings import Settings


def test_ai_lab_answers_selected_document_and_reports_missing_connection(client) -> None:
    documents = client.get("/api/knowledge/documents").json()
    refund = next(item for item in documents if item["filename"] == "refund_policy.txt")

    demo_response = client.post(
        "/api/ai/ask",
        json={
            "document_id": refund["id"],
            "question": "What approval is required before a refund?",
            "provider_mode": "demo",
        },
    )

    assert demo_response.status_code == 200
    demo_result = demo_response.json()
    assert demo_result["status"] == "READY"
    assert demo_result["answer"]
    assert demo_result["citations"]
    assert {citation["document"] for citation in demo_result["citations"]} == {"refund_policy.txt"}

    configured_response = client.post(
        "/api/ai/ask",
        json={
            "document_id": refund["id"],
            "question": "What approval is required before a refund?",
            "provider_mode": "configured",
        },
    )
    assert configured_response.status_code == 200
    assert configured_response.json()["status"] == "NOT_CONNECTED"
    assert "AI is not connected" in configured_response.json()["message"]


def test_ai_lab_reports_temporarily_unavailable_provider(client) -> None:
    documents = client.get("/api/knowledge/documents").json()
    refund = next(item for item in documents if item["filename"] == "refund_policy.txt")
    settings = Settings(
        llm_provider="real",
        llm_api_key=SecretStr("test-key"),
        llm_base_url="https://provider.invalid/v1",
    )

    with SessionLocal() as db:
        service = AILabService(db, settings)
        with patch(
            "app.application.ai_lab_service.OpenAICompatibleProvider.classify",
            side_effect=ConnectionError("provider is offline"),
        ):
            result = service.answer(
                refund["id"],
                "What approval is required before a refund?",
                "configured",
            )

    assert result.status == "UNAVAILABLE"
    assert result.message == "AI is currently unavailable. Check the connection and try again."


def test_demo_ai_distinguishes_no_context_from_disconnection(client) -> None:
    document = next(
        item
        for item in client.get("/api/knowledge/documents").json()
        if item["filename"] == "refund_policy.txt"
    )

    response = client.post(
        "/api/ai/ask",
        json={
            "document_id": document["id"],
            "question": "quantum horticulture satellites",
            "provider_mode": "demo",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "NO_CONTEXT"
    assert "Demo AI is available" in response.json()["message"]


def test_statistics_are_available_as_json(client) -> None:
    response = client.get("/api/statistics")

    assert response.status_code == 200
    assert response.json()["total"] == 0
    assert response.json()["automation_rate"] == 0


def test_manual_work_tasks_replies_and_case_deletion(client) -> None:
    case = client.post(
        "/api/cases",
        json={"title": "Manual reply case", "description": "The request needs human review."},
    ).json()
    case_id = case["id"]

    task_response = client.post(
        f"/cases/{case_id}/manual/tasks",
        data={
            "title": "Verify customer details",
            "notes": "Confirm the account owner before replying.",
            "assigned_to": "demo.operator",
        },
        follow_redirects=False,
    )
    assert task_response.status_code == 303

    manual_page = client.get(f"/cases/{case_id}/manual")
    assert "Verify customer details" in manual_page.text
    task_id = re.search(rf"/cases/{case_id}/manual/tasks/([^/]+)/complete", manual_page.text)
    assert task_id

    complete_response = client.post(
        f"/cases/{case_id}/manual/tasks/{task_id.group(1)}/complete",
        follow_redirects=False,
    )
    assert complete_response.status_code == 303
    assert "COMPLETED" in client.get(f"/cases/{case_id}/manual").text

    draft_response = client.post(
        f"/cases/{case_id}/manual/replies",
        data={
            "content": "We reviewed your request and need one additional account detail.",
            "author_name": "demo.operator",
            "action": "draft",
        },
        follow_redirects=False,
    )
    assert draft_response.status_code == 303

    manual_page = client.get(f"/cases/{case_id}/manual")
    assert "We reviewed your request" in manual_page.text
    reply_id = re.search(rf"/cases/{case_id}/manual/replies/([^/]+)/publish", manual_page.text)
    assert reply_id

    publish_response = client.post(
        f"/cases/{case_id}/manual/replies/{reply_id.group(1)}/publish",
        follow_redirects=False,
    )
    assert publish_response.status_code == 303
    assert client.get(f"/api/cases/{case_id}").json()["status"] == "COMPLETED"
    assert "PUBLISHED" in client.get(f"/cases/{case_id}/manual").text

    delete_response = client.delete(f"/api/cases/{case_id}")
    assert delete_response.status_code == 204
    assert client.get(f"/api/cases/{case_id}").status_code == 404
