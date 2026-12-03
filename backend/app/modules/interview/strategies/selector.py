"""Strategy registry for selecting interview question types per session."""

from app.domain.enums import InterviewType

_MIXED_CYCLE = (
    InterviewType.TECHNICAL,
    InterviewType.BEHAVIORAL,
    InterviewType.HR,
    InterviewType.RESUME_BASED,
)


def plan_question_types(interview_type: InterviewType, count: int) -> list[InterviewType]:
    """Return ordered list of question types for a session using Strategy registry."""
    if interview_type == InterviewType.MIXED:
        return [_MIXED_CYCLE[i % len(_MIXED_CYCLE)] for i in range(count)]
    return [interview_type for _ in range(count)]
