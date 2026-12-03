"""Guarded state machines for Session, Resume, and Evaluation lifecycles."""

from app.domain.enums import EvaluationStatus, ResumeStatus, SessionStatus
from app.domain.errors import StateTransitionError

_SESSION_TRANSITIONS: dict[SessionStatus, set[SessionStatus]] = {
    SessionStatus.IN_PROGRESS: {
        SessionStatus.COMPLETED,
        SessionStatus.INCOMPLETE,
        SessionStatus.EXPIRED,
    },
    SessionStatus.COMPLETED: set(),
    SessionStatus.INCOMPLETE: set(),
    SessionStatus.EXPIRED: set(),
}

_RESUME_TRANSITIONS: dict[ResumeStatus, set[ResumeStatus]] = {
    ResumeStatus.UPLOADED: {ResumeStatus.PROCESSING, ResumeStatus.FAILED},
    ResumeStatus.PROCESSING: {ResumeStatus.ANALYZED, ResumeStatus.FAILED},
    ResumeStatus.ANALYZED: set(),
    ResumeStatus.FAILED: set(),
}

_EVALUATION_TRANSITIONS: dict[EvaluationStatus, set[EvaluationStatus]] = {
    EvaluationStatus.PENDING: {EvaluationStatus.COMPLETED},
    EvaluationStatus.COMPLETED: set(),
}


def transition_session(current: SessionStatus, target: SessionStatus) -> SessionStatus:
    """Validate and return the next session status."""
    if target not in _SESSION_TRANSITIONS[current]:
        raise StateTransitionError(f"Cannot transition session from {current} to {target}")
    return target


def transition_resume(current: ResumeStatus, target: ResumeStatus) -> ResumeStatus:
    """Validate and return the next resume status."""
    if target not in _RESUME_TRANSITIONS[current]:
        raise StateTransitionError(f"Cannot transition resume from {current} to {target}")
    return target


def transition_evaluation(current: EvaluationStatus, target: EvaluationStatus) -> EvaluationStatus:
    """Validate and return the next evaluation status."""
    if target not in _EVALUATION_TRANSITIONS[current]:
        raise StateTransitionError(f"Cannot transition evaluation from {current} to {target}")
    return target
