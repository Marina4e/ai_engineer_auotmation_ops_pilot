def test_upload_and_list_txt_document(client) -> None:
    response = client.post(
        "/api/knowledge/documents",
        files={
            "file": (
                "sla.txt",
                "SLA для термінових звернень становить дві години.",
                "text/plain",
            )
        },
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


def test_document_can_be_deleted_with_its_chunks(client) -> None:
    uploaded = client.post(
        "/api/knowledge/documents",
        files={"file": ("temporary_policy.txt", b"Temporary policy for deletion.", "text/plain")},
    ).json()

    deleted = client.delete(f"/api/knowledge/documents/{uploaded['id']}")

    assert deleted.status_code == 204
    documents = client.get("/api/knowledge/documents").json()
    assert uploaded["id"] not in {document["id"] for document in documents}
    assert client.delete(f"/api/knowledge/documents/{uploaded['id']}").status_code == 404
