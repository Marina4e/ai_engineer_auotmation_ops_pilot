import json
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.ai.llm_provider import LLMProvider
from app.ai.prompts import ACTION_SYSTEM_PROMPT, CLASSIFICATION_SYSTEM_PROMPT, DRAFT_SYSTEM_PROMPT
from app.ai.schemas import ActionProposal, ClassificationOutput, GroundedAnswer
from app.application.retry import retry
from app.infrastructure.settings import Settings

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, settings: Settings):
        if not settings.llm_api_key:
            raise ValueError("OPSPILOT_LLM_API_KEY is required when LLM_PROVIDER=real")
        self.settings = settings

    def classify(self, text: str) -> ClassificationOutput:
        return self._structured(CLASSIFICATION_SYSTEM_PROMPT, text, ClassificationOutput)

    def draft_answer(
        self, text: str, classification: ClassificationOutput, context: list[dict[str, Any]]
    ) -> GroundedAnswer:
        payload = {
            "request": text,
            "classification": classification.model_dump(mode="json"),
            "trusted_context": context,
        }
        return self._structured(
            DRAFT_SYSTEM_PROMPT, json.dumps(payload, ensure_ascii=False), GroundedAnswer
        )

    def propose_action(
        self, case_id: str, text: str, classification: ClassificationOutput, answer: GroundedAnswer
    ) -> ActionProposal:
        payload = {
            "case_id": case_id,
            "request": text,
            "classification": classification.model_dump(mode="json"),
            "draft": answer.model_dump(mode="json"),
        }
        return self._structured(
            ACTION_SYSTEM_PROMPT, json.dumps(payload, ensure_ascii=False), ActionProposal
        )

    @retry(attempts=3, base_delay=0.25, retry_on=(httpx.TimeoutException, httpx.NetworkError))
    def _structured(self, system_prompt: str, user_text: str, schema: type[SchemaT]) -> SchemaT:
        endpoint = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"
        response = httpx.post(
            endpoint,
            headers={"Authorization": f"Bearer {self.settings.llm_api_key.get_secret_value()}"},
            json={
                "model": self.settings.llm_model,
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_text},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": schema.__name__,
                        "strict": True,
                        "schema": schema.model_json_schema(),
                    },
                },
            },
            timeout=self.settings.llm_timeout_seconds,
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return schema.model_validate_json(content)
