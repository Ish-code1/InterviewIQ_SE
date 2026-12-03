"""Strategy registry of evaluation criteria by interview type."""

from app.domain.enums import InterviewType

EVALUATION_CRITERIA: dict[InterviewType, tuple[str, ...]] = {
    InterviewType.TECHNICAL: ("correctness", "depth", "clarity", "trade_offs"),
    InterviewType.HR: ("communication", "culture_fit", "clarity", "professionalism"),
    InterviewType.BEHAVIORAL: ("star_structure", "ownership", "impact", "clarity"),
    InterviewType.RESUME_BASED: ("authenticity", "technical_depth", "impact", "clarity"),
    InterviewType.MIXED: ("clarity", "relevance", "depth", "structure"),
}


def get_criteria_for_type(interview_type: InterviewType) -> tuple[str, ...]:
    """Return evaluation criteria names for the given interview type."""
    return EVALUATION_CRITERIA.get(interview_type, EVALUATION_CRITERIA[InterviewType.MIXED])
