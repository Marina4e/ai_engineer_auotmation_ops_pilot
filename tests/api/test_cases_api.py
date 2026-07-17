def test_health(client) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "llm_provider": "fake",
        "workflow_mode": "inline",
    }


def test_case_crud_and_technical_workflow(client) -> None:
    created = client.post(
        "/api/cases",
        json={
            "title": "API timeout",
            "description": "Наш API возвращает timeout и ошибку 503. Нужна помощь.",
        },
    )
    assert created.status_code == 201
    case_id = created.json()["id"]

    started = client.post(
        f"/api/cases/{case_id}/run", headers={"Idempotency-Key": "technical-demo"}
    )
    assert started.status_code == 202
    assert started.json()["status"] == "COMPLETED"

    run = client.get(f"/api/runs/{started.json()['run_id']}")
    assert run.status_code == 200
    payload = run.json()
    assert payload["classification_data"]["category"] == "technical_support"
    assert payload["draft_answer"]["citations"]
    assert payload["proposed_action"]["tool_name"] == "create_support_ticket"
    assert payload["tool_calls"][0]["status"] == "SUCCEEDED"


def test_idempotency_key_reuses_run(client) -> None:
    case_id = client.post(
        "/api/cases", json={"title": "Login issue", "description": "I cannot login to my account"}
    ).json()["id"]

    first = client.post(f"/api/cases/{case_id}/run", headers={"Idempotency-Key": "same-run"})
    second = client.post(f"/api/cases/{case_id}/run", headers={"Idempotency-Key": "same-run"})

    assert first.json()["run_id"] == second.json()["run_id"]
    assert second.json()["reused"] is True


def test_missing_case_returns_404(client) -> None:
    assert client.get("/api/cases/not-found").status_code == 404
    assert client.post("/api/cases/not-found/run").status_code == 404


def test_case_attachment_is_extracted_and_used(client) -> None:
    case_id = client.post(
        "/api/cases",
        json={"title": "Attached issue", "description": "Подробности находятся во вложении."},
    ).json()["id"]
    uploaded = client.post(
        f"/api/cases/{case_id}/attachment",
        files={
            "file": (
                "error.txt",
                "API не работает и возвращает timeout 503.",
                "text/plain",
            )
        },
    )

    assert uploaded.status_code == 200
    assert uploaded.json()["attachment_path"].endswith("-error.txt")
    run = client.post(f"/api/cases/{case_id}/run").json()
    details = client.get(f"/api/runs/{run['run_id']}").json()
    assert details["classification_data"]["category"] == "technical_support"
