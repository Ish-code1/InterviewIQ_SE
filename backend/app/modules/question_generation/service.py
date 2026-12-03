"""AI question generation service with validated bank fallback."""

import logging
from dataclasses import dataclass
from uuid import UUID

from app.domain.enums import QuestionOrigin
from app.domain.errors import DomainError
from app.domain.ports.question_generator import QuestionGenerationRequest, QuestionGenerator
from app.modules.question_bank.service import QuestionBankService
from app.modules.question_generation.fallback import select_bank_fallback
from app.modules.question_generation.validator import validate_generated_question

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class SelectedQuestion:
    """Question selected for an interview session."""

    question_id: UUID | None
    text: str
    topic: str
    origin: QuestionOrigin
    answer_guidance: str | None


class QuestionGenerationService:
    """Generates validated AI questions with automatic bank fallback."""

    def __init__(
        self,
        generator: QuestionGenerator,
        bank_service: QuestionBankService,
    ) -> None:
        self._generator = generator
        self._bank_service = bank_service

    async def generate_or_fallback(
        self,
        request: QuestionGenerationRequest,
        exclude_ids: tuple[UUID, ...] = (),
    ) -> SelectedQuestion | None:
        """Generate an AI question or fall back to the question bank on failure."""
        try:
            raw = await self._generator.generate(request)
            valid = validate_generated_question(raw, request.exclude_texts)
            return SelectedQuestion(
                question_id=None,
                text=valid.text,
                topic=valid.topic,
                origin=QuestionOrigin.AI,
                answer_guidance=valid.answer_guidance,
            )
        except DomainError as exc:
            logger.warning("AI question generation failed (%s); using bank fallback", exc.code)
            bank_q = await select_bank_fallback(
                self._bank_service,
                request.interview_type,
                request.difficulty,
                exclude_ids,
            )
            if bank_q is None:
                return None
            return SelectedQuestion(
                question_id=bank_q.id,
                text=bank_q.text,
                topic=bank_q.topic,
                origin=QuestionOrigin.BANK,
                answer_guidance=bank_q.answer_guidance,
            )
