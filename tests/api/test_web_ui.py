from pathlib import Path


def test_dashboard_is_english_and_permanently_dark(client) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert '<html lang="en">' in response.text
    assert "Every AI decision" in response.text
    assert 'id="theme-toggle"' not in response.text
    assert "opspilot-theme" not in response.text

    stylesheet = Path("app/static/app.css").read_text(encoding="utf-8")
    assert "color-scheme: dark" in stylesheet
    assert 'html[data-theme="light"]' not in stylesheet
    assert '"Poppins"' in stylesheet
    assert '"Montserrat"' in stylesheet


def test_knowledge_picker_links_to_ai_lab_and_shows_selected_filename(client) -> None:
    response = client.get("/knowledge")

    assert response.status_code == 200
    assert "What does “indexed” mean?" not in response.text
    assert "READY FOR AI SEARCH" in response.text
    assert "Ask this document" in response.text
    assert "Delete this document" in response.text
    assert "/knowledge/documents/" in response.text
    assert "/ai-lab?document_id=" in response.text
    assert "data-file-picker" in response.text
    assert 'data-default-label="Choose file"' in response.text

    script = Path("app/static/app.js").read_text(encoding="utf-8")
    assert "input.files?.[0]" in script
    assert "selectedFile?.name" in script
    assert "AI is thinking" in script
    assert "selectedOptions" in script
    assert "Use example" in response.text or "data-use-example" in script


def test_ai_lab_explains_demo_mode_and_prefills_a_working_question(client) -> None:
    document = next(
        item
        for item in client.get("/api/knowledge/documents").json()
        if item["filename"] == "refund_policy.txt"
    )

    response = client.get(f"/ai-lab?document_id={document['id']}")

    assert response.status_code == 200
    assert "Demo AI available offline" in response.text
    assert "Where this button sends the question" in response.text
    assert "What approval is required before a refund?" in response.text
    assert "Get answer from this document" in response.text


def test_document_can_be_deleted_from_knowledge_page(client) -> None:
    document = client.post(
        "/api/knowledge/documents",
        files={"file": ("browser_delete.txt", b"Delete this browser document.", "text/plain")},
    ).json()

    response = client.post(f"/knowledge/documents/{document['id']}/delete", follow_redirects=False)

    assert response.status_code == 303
    assert "browser_delete.txt" not in client.get("/knowledge").text
