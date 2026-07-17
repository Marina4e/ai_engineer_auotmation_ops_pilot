import io
import re
from datetime import UTC, datetime
from pathlib import Path

from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.embeddings import cosine_similarity, embed_text
from app.domain.models import KnowledgeChunk, KnowledgeDocument
from app.infrastructure.settings import Settings


class RetrievalService:
    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings

    def index_bytes(
        self, filename: str, content: bytes, source_type: str = "upload"
    ) -> KnowledgeDocument:
        safe_name = Path(filename).name
        suffix = Path(safe_name).suffix.lower()
        if suffix not in {".txt", ".pdf"}:
            raise ValueError("Only TXT and PDF documents are supported")
        if suffix == ".pdf":
            reader = PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        else:
            text = content.decode("utf-8-sig")
        return self.index_text(safe_name, text, source_type)

    def index_text(self, filename: str, text: str, source_type: str = "seed") -> KnowledgeDocument:
        cleaned = self._sanitize_document(text)
        chunks = self._chunk_text(cleaned)
        if not chunks:
            raise ValueError("Document does not contain indexable text")
        document = KnowledgeDocument(
            filename=Path(filename).name,
            source_type=source_type,
            status="INDEXED",
            indexed_at=datetime.now(UTC),
        )
        self.db.add(document)
        self.db.flush()
        for number, chunk in enumerate(chunks):
            self.db.add(
                KnowledgeChunk(
                    document_id=document.id,
                    chunk_number=number,
                    content=chunk,
                    embedding=embed_text(chunk),
                    chunk_metadata={"trust_level": "untrusted_reference", "source": source_type},
                )
            )
        self.db.commit()
        return document

    def retrieve(self, query: str, document_id: str | None = None) -> list[dict[str, object]]:
        query_embedding = embed_text(query)
        statement = select(KnowledgeChunk).options(selectinload(KnowledgeChunk.document))
        if document_id:
            statement = statement.where(KnowledgeChunk.document_id == document_id)
        chunks = self.db.scalars(statement).all()
        scored = [(cosine_similarity(query_embedding, chunk.embedding), chunk) for chunk in chunks]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "document": chunk.document.filename,
                "chunk": chunk.chunk_number,
                "content": chunk.content,
                "score": round(score, 4),
            }
            for score, chunk in scored[: self.settings.retrieval_top_k]
            if score >= self.settings.retrieval_min_score
        ]

    def list_documents(self) -> list[KnowledgeDocument]:
        return list(
            self.db.scalars(
                select(KnowledgeDocument)
                .options(selectinload(KnowledgeDocument.chunks))
                .order_by(KnowledgeDocument.created_at.desc())
            ).all()
        )

    def get_document(self, document_id: str) -> KnowledgeDocument | None:
        return self.db.scalar(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.id == document_id)
            .options(selectinload(KnowledgeDocument.chunks))
        )

    def delete_document(self, document_id: str) -> bool:
        document = self.get_document(document_id)
        if not document:
            return False
        self.db.delete(document)
        self.db.commit()
        return True

    @staticmethod
    def _sanitize_document(text: str) -> str:
        text = text.replace("\x00", " ")
        text = re.sub(r"[\t ]+", " ", text)
        return re.sub(r"\n{3,}", "\n\n", text).strip()[:200_000]

    @staticmethod
    def _chunk_text(text: str, size: int = 800, overlap: int = 120) -> list[str]:
        if not text:
            return []
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = min(len(text), start + size)
            if end < len(text):
                boundary = text.rfind(" ", start + size // 2, end)
                if boundary > start:
                    end = boundary
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= len(text):
                break
            start = max(end - overlap, start + 1)
        return chunks


DEMO_DOCUMENTS = {
    "refund_policy.txt": (
        "Refund policy. A customer may request a payment review within 14 days. For a duplicate "
        "charge, the billing operator verifies transaction identifiers. Every refund requires "
        "explicit human approval. The automated system may create a refund request but must not "
        "claim that the money has already been returned."
    ),
    "technical_support_sla.txt": (
        "High-priority technical cases receive an initial response within two hours. API errors "
        "should include the time, endpoint, response code, and trace ID. The system may create a "
        "technical support ticket automatically and route it to the support team."
    ),
    "account_security_policy.txt": (
        "If account compromise is suspected, the user should change the password and end active "
        "sessions. Security incidents are always escalated to an operator. Account data must not "
        "be changed and secrets must not be disclosed before the user's identity is verified."
    ),
}


def seed_demo_knowledge(db: Session, settings: Settings) -> None:
    if not settings.seed_demo_knowledge:
        return
    existing = set(db.scalars(select(KnowledgeDocument.filename)).all())
    service = RetrievalService(db, settings)
    for filename, content in DEMO_DOCUMENTS.items():
        if filename not in existing:
            service.index_text(filename, content)
