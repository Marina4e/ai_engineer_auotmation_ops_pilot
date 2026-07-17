from app.ai.embeddings import cosine_similarity, embed_text
from app.application.retrieval_service import RetrievalService


def test_cosine_similarity_prefers_shared_terms() -> None:
    query = embed_text("повторне списання повернення")
    relevant = embed_text("повернення у разі повторного списання")
    irrelevant = embed_text("налаштування технічного API")

    assert cosine_similarity(query, relevant) > cosine_similarity(query, irrelevant)


def test_chunking_preserves_long_document() -> None:
    chunks = RetrievalService._chunk_text("policy " * 500, size=200, overlap=30)

    assert len(chunks) > 5
    assert all(len(chunk) <= 200 for chunk in chunks)
