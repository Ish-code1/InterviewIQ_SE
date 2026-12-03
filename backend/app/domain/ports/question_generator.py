"""AI question generation port."""

from dataclasses import dataclass
from typing import Protocol

from app.domain.enums import Difficulty, ExperienceLevel, InterviewType


@dataclass(frozen=True)
class QuestionGenerationRequest:
    """Input context for generating an interview question."""

    target_role: str
    experience_level: ExperienceLevel
    topic: str
    difficulty: Difficulty
    interview_type: InterviewType
    resume_summary: str | None = None
    weak_topics: tuple[str, ...] = ()
    exclude_texts: tuple[str, ...] = ()


@dataclass(frozen=True)
class GeneratedQuestion:
    """Validated AI-generated interview question."""

    text: str
    topic: str
    answer_guidance: str | None = None


class QuestionGenerator(Protocol):
    """Generates interview questions from candidate context."""

    async def generate(self, request: QuestionGenerationRequest) -> GeneratedQuestion:
        """Generate a single interview question."""
        ...
