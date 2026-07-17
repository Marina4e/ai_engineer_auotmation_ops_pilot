import re
from pathlib import Path

from sqlalchemy.orm import Session

from app.ai.fake_provider import FakeLLMProvider
from app.ai.real_provider import OpenAICompatibleProvider
from app.ai.schemas import DocumentAnswer
from app.application.retrieval_service import RetrievalService
from app.infrastructure.settings import Settings


class AILabService:
    def __init__(self, db: Session, settings: Settings):
        self.db = db
        self.settings = settings
        self.retrieval = RetrievalService(db, settings)

    @property
    def configured_available(self) -> bool:
        return self.settings.llm_provider == "real" and bool(self.settings.llm_api_key)

    @staticmethod
    def example_question(filename: str) -> str:
        lowered = filename.lower()
        if "refund" in lowered or "billing" in lowered:
            return "What approval is required before a refund?"
        if "technical" in lowered or "support" in lowered or "sla" in lowered:
            return "What information should an API error report include?"
        if "security" in lowered or "account" in lowered:
            return "What should happen when account compromise is suspected?"
        words = [
            word
            for word in re.findall(r"[a-z0-9]+", Path(filename).stem.lower())
            if word not in {"demo", "document", "policy", "en", "txt", "pdf"}
        ]
        topic = " ".join(words[:6]) or "its main topic"
        return f"What does this document say about {topic}?"

    def answer(self, document_id: str, question: str, provider_mode: str) -> DocumentAnswer:
        document = self.retrieval.get_document(document_id)
        if not document:
            raise LookupError("Knowledge document not found")

        if provider_mode == "configured":
            if not self.configured_available:
                return DocumentAnswer(
                    status="NOT_CONNECTED",
                    provider="configured",
                    model=self.settings.llm_model,
                    message=(
                        "AI is not connected. Choose Demo AI or configure the real LLM "
                        "environment variables shown below."
                    ),
                )
            try:
                provider = OpenAICompatibleProvider(self.settings)
            except ValueError:
                return DocumentAnswer(
                    status="NOT_CONNECTED",
                    provider="configured",
                    model=self.settings.llm_model,
                    message="AI is not connected. Check the LLM API key and provider settings.",
                )
        else:
            provider_mode = "demo"
            provider = FakeLLMProvider()

        sources = self.retrieval.retrieve(question, document_id=document.id)
        if not sources:
            return DocumentAnswer(
                status="NO_CONTEXT",
                provider=provider_mode,
                model=self.settings.llm_model if provider_mode == "configured" else "fake-rules-v1",
                message=(
                    "Demo AI is available, but retrieval found no matching evidence in this "
                    "document. Use the working example question or ask about words that appear "
                    "in the selected source."
                    if provider_mode == "demo"
                    else "The configured AI request reached retrieval, but no matching evidence "
                    "was found in this document. Try a more specific question."
                ),
            )

        try:
            classification = provider.classify(question)
            grounded = provider.draft_answer(question, classification, sources)
        except Exception:  # AI connection boundary: return a safe browser state
            return DocumentAnswer(
                status="UNAVAILABLE",
                provider=provider_mode,
                model=self.settings.llm_model if provider_mode == "configured" else "fake-rules-v1",
                message="AI is currently unavailable. Check the connection and try again.",
            )

        return DocumentAnswer(
            status="READY",
            provider=provider_mode,
            model=self.settings.llm_model if provider_mode == "configured" else "fake-rules-v1",
            message=f"Answer generated from {document.filename}.",
            answer=grounded.answer,
            citations=grounded.citations,
            confidence=grounded.confidence,
        )
