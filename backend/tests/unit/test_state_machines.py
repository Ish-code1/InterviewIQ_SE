"""Unit tests for domain state machines and settings validation."""

import pytest
from app.config import Settings
from app.domain.enums import EvaluationStatus, ResumeStatus, SessionStatus
from app.domain.errors import StateTransitionError
from app.domain.state_machines import (
    transition_evaluation,
    transition_resume,
    transition_session,
)


def test_session_valid_and_invalid_transitions() -> None:
    assert transition_session(SessionStatus.IN_PROGRESS, SessionStatus.COMPLETED) == (
        SessionStatus.COMPLETED
    )
    assert transition_session(SessionStatus.IN_PROGRESS, SessionStatus.INCOMPLETE) == (
        SessionStatus.INCOMPLETE
    )
    assert transition_session(SessionStatus.IN_PROGRESS, SessionStatus.EXPIRED) == (
        SessionStatus.EXPIRED
    )
    with pytest.raises(StateTransitionError):
        transition_session(SessionStatus.COMPLETED, SessionStatus.IN_PROGRESS)


def test_resume_valid_and_invalid_transitions() -> None:
    assert transition_resume(ResumeStatus.UPLOADED, ResumeStatus.PROCESSING) == (
        ResumeStatus.PROCESSING
    )
    assert transition_resume(ResumeStatus.PROCESSING, ResumeStatus.ANALYZED) == (
        ResumeStatus.ANALYZED
    )
    assert transition_resume(ResumeStatus.PROCESSING, ResumeStatus.FAILED) == ResumeStatus.FAILED
    with pytest.raises(StateTransitionError):
        transition_resume(ResumeStatus.FAILED, ResumeStatus.ANALYZED)


def test_evaluation_valid_and_invalid_transitions() -> None:
    assert transition_evaluation(EvaluationStatus.PENDING, EvaluationStatus.COMPLETED) == (
        EvaluationStatus.COMPLETED
    )
    with pytest.raises(StateTransitionError):
        transition_evaluation(EvaluationStatus.COMPLETED, EvaluationStatus.PENDING)


def test_production_rejects_default_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(app_env="production", _env_file=None)
