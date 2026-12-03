"""Domain enumerations shared across layers."""

from enum import StrEnum


class Role(StrEnum):
    """User authorization role."""

    CANDIDATE = "CANDIDATE"
    ADMIN = "ADMIN"


class TokenPurpose(StrEnum):
    """Purpose of a single-use token."""

    EMAIL_VERIFY = "EMAIL_VERIFY"
    PASSWORD_RESET = "PASSWORD_RESET"  # noqa: S105


class ExperienceLevel(StrEnum):
    """Candidate experience level."""

    FRESHER = "FRESHER"
    JUNIOR = "JUNIOR"
    MID = "MID"
    SENIOR = "SENIOR"


class InterviewType(StrEnum):
    """Supported mock interview types."""

    TECHNICAL = "TECHNICAL"
    HR = "HR"
    BEHAVIORAL = "BEHAVIORAL"
    RESUME_BASED = "RESUME_BASED"
    MIXED = "MIXED"


class Difficulty(StrEnum):
    """Question difficulty tier."""

    EASY = "EASY"
    MEDIUM = "MEDIUM"
    HARD = "HARD"


class RoleTrack(StrEnum):
    """Target role track for question bank categories."""

    DEVELOPER = "DEVELOPER"
    ANALYST = "ANALYST"
    TESTER = "TESTER"


class ResumeStatus(StrEnum):
    """Lifecycle status of an uploaded resume."""

    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    ANALYZED = "ANALYZED"
    FAILED = "FAILED"


class SessionStatus(StrEnum):
    """Lifecycle status of an interview session."""

    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    INCOMPLETE = "INCOMPLETE"
    EXPIRED = "EXPIRED"


class QuestionOrigin(StrEnum):
    """Source of a session question."""

    BANK = "BANK"
    AI = "AI"


class EvaluationStatus(StrEnum):
    """Lifecycle status of an answer evaluation."""

    PENDING = "PENDING"
    COMPLETED = "COMPLETED"


class ReportStatus(StrEnum):
    """Moderation status of a question report."""

    OPEN = "OPEN"
    RESOLVED = "RESOLVED"
    DISMISSED = "DISMISSED"


class AICallStatus(StrEnum):
    """Outcome status of an external LLM call."""

    OK = "OK"
    ERROR = "ERROR"
    TIMEOUT = "TIMEOUT"
    INVALID = "INVALID"
