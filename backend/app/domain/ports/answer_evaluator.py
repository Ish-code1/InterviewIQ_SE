"""AI answer evaluation port."""

from dataclasses import dataclass
from typing import Protocol

from app.domain.enums import Difficulty, InterviewType


@dataclass(frozen=True)
class AnswerEvaluationRequest:
    """Input payload for evaluating a candidate answer."""

    question_text: str
    answer_text: str
    topic: str
    interview_type: InterviewType
    difficulty: Difficulty
    answer_guidance: str | None = None


@dataclass(frozen=True)
class AnswerEvaluationResult:
    """Structured advisory evaluation result."""

    score: float
    rationale: str
    criteria_scores: dict[str, float]
    is_advisory: bool = True


class AnswerEvaluator(Protocol):
    """Evaluates candidate answers against interview criteria."""

    async def evaluate(self, request: AnswerEvaluationRequest) -> AnswerEvaluationResult:
        """Score and explain a candidate answer."""
        ...
