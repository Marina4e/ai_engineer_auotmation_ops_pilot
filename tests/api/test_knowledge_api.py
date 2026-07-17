def test_upload_and_list_txt_document(client) -> None:
    response = client.post(
        "/api/knowledge/documents",
        files={"file": ("sla.txt", "SLA для срочных обращений составляет два часа.", "text/plain")},
    )

    assert response.status_code == 201
    assert response.json()["filename"] == "sla.txt"
    assert response.json()["chunk_count"] == 1
    filenames = [item["filename"] for item in client.get("/api/knowledge/documents").json()]
    assert "sla.txt" in filenames


def test_unsupported_document_is_rejected(client) -> None:
    response = client.post(
        "/api/knowledge/documents",
        files={"file": ("payload.exe", b"not allowed", "application/octet-stream")},
    )

    assert response.status_code == 422
