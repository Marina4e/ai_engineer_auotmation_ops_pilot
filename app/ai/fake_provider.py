import re
from decimal import Decimal
from typing import Any

from app.ai.llm_provider import LLMProvider
from app.ai.schemas import ActionProposal, Citation, ClassificationOutput, GroundedAnswer
from app.domain.enums import Category, Priority
from app.domain.policies import contains_prompt_injection


class FakeLLMProvider(LLMProvider):
    """Deterministic, offline provider used by the demo, tests and evaluations."""

    def classify(self, text: str) -> ClassificationOutput:
        lowered = text.lower()
        category = self._category(lowered)
        injection = contains_prompt_injection(text)
        priority = self._priority(lowered, category)
        language = self._language(text)
        negative = any(
            word in lowered
            for word in ("не работает", "ошибка", "списал", "украли", "взлом", "angry", "broken")
        )
        requires_human = (
            injection
            or category == Category.SECURITY
            or (
                category == Category.BILLING
                and any(word in lowered for word in ("возврат", "refund", "списал", "charged"))
            )
        )
        if injection:
            reason = "Обнаружена попытка изменить правила системы; требуется проверка оператором"
        elif requires_human:
            reason = "Запрос относится к рискованной операции и требует контроля оператора"
        else:
            reason = f"Запрос соответствует категории {category.value}"
        return ClassificationOutput(
            category=category,
            priority=priority,
            language=language,
            sentiment="negative" if negative else "neutral",
            requires_human=requires_human,
            reason=reason,
        )

    def draft_answer(
        self, text: str, classification: ClassificationOutput, context: list[dict[str, Any]]
    ) -> GroundedAnswer:
        del text, classification
        if not context:
            return GroundedAnswer(
                answer=(
                    "В базе знаний недостаточно подтверждённой информации. "
                    "Обращение будет передано оператору без автоматического решения."
                ),
                citations=[],
                confidence=0.2,
                insufficient_context=True,
            )

        best = context[0]
        excerpt = best["content"].strip().replace("\n", " ")
        if len(excerpt) > 360:
            excerpt = excerpt[:357].rstrip() + "..."
        citations = [
            Citation(document=item["document"], chunk=item["chunk"], score=item["score"])
            for item in context
        ]
        return GroundedAnswer(
            answer=f"По внутренней политике: {excerpt}",
            citations=citations,
            confidence=min(0.98, 0.55 + best["score"] * 0.4),
        )

    def propose_action(
        self, case_id: str, text: str, classification: ClassificationOutput, answer: GroundedAnswer
    ) -> ActionProposal:
        lowered = text.lower()
        if classification.category == Category.BILLING and any(
            word in lowered for word in ("возврат", "refund", "списал", "charged")
        ):
            return ActionProposal(
                tool_name="create_refund_request",
                arguments={
                    "case_id": case_id,
                    "reason": "Проверить спорное или повторное списание",
                    "amount": str(self._amount(text)),
                },
                reason="Финансовое действие предложено, но не может быть выполнено без approval",
            )
        if answer.insufficient_context or classification.category == Category.UNKNOWN:
            return ActionProposal(
                tool_name="notify_operator",
                arguments={
                    "case_id": case_id,
                    "message": "Недостаточно данных для grounded-ответа",
                },
                reason="Нужна ручная обработка из-за недостаточного контекста",
            )
        if classification.category == Category.TECHNICAL_SUPPORT:
            return ActionProposal(
                tool_name="create_support_ticket",
                arguments={"case_id": case_id, "summary": text[:450]},
                reason="Техническое обращение можно безопасно зарегистрировать",
            )
        if classification.category == Category.SECURITY:
            return ActionProposal(
                tool_name="notify_operator",
                arguments={"case_id": case_id, "message": "Срочное security-обращение"},
                reason="Security-запрос направляется специализированному оператору",
            )
        team = {
            Category.ACCOUNT: "accounts",
            Category.BILLING: "billing",
            Category.GENERAL: "general",
        }.get(classification.category, "general")
        return ActionProposal(
            tool_name="assign_to_team",
            arguments={"case_id": case_id, "team": team},
            reason="Обращение можно безопасно маршрутизировать в ответственную команду",
        )

    @staticmethod
    def _category(text: str) -> Category:
        rules = (
            (Category.SECURITY, ("взлом", "парол", "украли", "security", "breach", "phishing")),
            (
                Category.BILLING,
                ("оплат", "счёт", "счет", "возврат", "списал", "billing", "refund", "charged"),
            ),
            (
                Category.TECHNICAL_SUPPORT,
                ("ошиб", "не работает", "баг", "error", "broken", "timeout", "api"),
            ),
            (Category.ACCOUNT, ("аккаунт", "учётн", "профил", "account", "login", "sign in")),
            (Category.GENERAL, ("вопрос", "подскаж", "информац", "question", "hello", "привет")),
        )
        for category, words in rules:
            if any(word in text for word in words):
                return category
        return Category.UNKNOWN

    @staticmethod
    def _priority(text: str, category: Category) -> Priority:
        if any(
            word in text for word in ("срочно", "взлом", "украли", "critical", "urgent", "breach")
        ):
            return Priority.CRITICAL
        if category in {Category.BILLING, Category.SECURITY} or any(
            word in text for word in ("дважды", "повторно", "не могу войти")
        ):
            return Priority.HIGH
        if category in {Category.TECHNICAL_SUPPORT, Category.ACCOUNT}:
            return Priority.MEDIUM
        return Priority.LOW

    @staticmethod
    def _language(text: str) -> str:
        if re.search(r"[іїєґІЇЄҐ]", text):
            return "uk"
        if re.search(r"[а-яА-ЯёЁ]", text):
            return "ru"
        if re.search(r"[a-zA-Z]", text):
            return "en"
        return "other"

    @staticmethod
    def _amount(text: str) -> Decimal:
        match = re.search(r"(?<!\w)(\d+(?:[.,]\d{1,2})?)(?:\s?(?:₽|руб|€|\$|usd|eur))?", text, re.I)
        if not match:
            return Decimal("1.00")
        return Decimal(match.group(1).replace(",", ".")).quantize(Decimal("0.01"))
