from abc import ABC, abstractmethod
from typing import Any

from app.ai.schemas import ActionProposal, ClassificationOutput, GroundedAnswer


class LLMProvider(ABC):
    @abstractmethod
    def classify(self, text: str) -> ClassificationOutput:
        raise NotImplementedError

    @abstractmethod
    def draft_answer(
        self, text: str, classification: ClassificationOutput, context: list[dict[str, Any]]
    ) -> GroundedAnswer:
        raise NotImplementedError

    @abstractmethod
    def propose_action(
        self, case_id: str, text: str, classification: ClassificationOutput, answer: GroundedAnswer
    ) -> ActionProposal:
        raise NotImplementedError
