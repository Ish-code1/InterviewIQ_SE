"""Question bank fallback selector when AI generation fails."""

from uuid import UUID

from app.domain.entities import Question
from app.domain.enums import Difficulty, InterviewType
from app.domain.ports.repositories import QuestionFilter
from app.modules.question_bank.service import QuestionBankService


async def select_bank_fallback(
    bank_service: QuestionBankService,
    interview_type: InterviewType,
    difficulty: Difficulty,
    exclude_ids: tuple[UUID, ...],
) -> Question | None:
    """Select an active bank question matching type/difficulty, relaxing filters if needed."""
    eff_type = None if interview_type == InterviewType.MIXED else interview_type
    candidates, _ = await bank_service.list_questions(
        QuestionFilter(
            interview_type=eff_type,
            difficulty=difficulty,
            active_only=True,
            exclude_ids=exclude_ids,
            page=1,
            page_size=20,
        )
    )
    if candidates:
        return candidates[0]
    relaxed, _ = await bank_service.list_questions(
        QuestionFilter(
            interview_type=eff_type,
            active_only=True,
            exclude_ids=exclude_ids,
            page=1,
            page_size=20,
        )
    )
    if relaxed:
        return relaxed[0]
    any_active, _ = await bank_service.list_questions(
        QuestionFilter(active_only=True, exclude_ids=exclude_ids, page=1, page_size=1)
    )
    return any_active[0] if any_active else None
