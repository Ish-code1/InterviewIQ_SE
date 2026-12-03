"""Resume analysis port."""

from dataclasses import dataclass
from typing import Any, Protocol


@dataclass(frozen=True)
class ResumeAnalysisResult:
    """Structured resume analysis output."""

    skills: tuple[str, ...]
    experience_summary: str
    projects: tuple[str, ...]
    education: tuple[str, ...]
    suggested_topics: tuple[str, ...]
    raw_structured: dict[str, Any]


@dataclass(frozen=True)
class ResumeFeedbackResult:
    """Advisory resume feedback output."""

    strengths: tuple[str, ...]
    gaps: tuple[str, ...]
    recommendations: tuple[str, ...]
    is_advisory: bool = True


class ResumeAnalyzer(Protocol):
    """Analyzes resume text and produces advisory feedback."""

    async def analyze(self, resume_text: str) -> ResumeAnalysisResult:
        """Extract structured profile signals from resume text."""
        ...

    async def feedback(
        self, resume_text: str, target_role: str
    ) -> ResumeFeedbackResult:
        """Generate advisory feedback tailored to the target role."""
        ...
