"""Domain exception hierarchy."""

from typing import Any


class DomainError(Exception):
    """Base class for all domain-level errors."""

    code: str = "DOMAIN_ERROR"
    http_status: int = 400

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class AuthenticationError(DomainError):
    """Raised when authentication credentials are invalid."""

    code = "AUTHENTICATION_FAILED"
    http_status = 401


class AccountLockedError(DomainError):
    """Raised when login is attempted on a locked account."""

    code = "ACCOUNT_LOCKED"
    http_status = 423


class EmailNotVerifiedError(DomainError):
    """Raised when an unverified account requires email verification."""

    code = "EMAIL_NOT_VERIFIED"
    http_status = 403


class TokenInvalidError(DomainError):
    """Raised when a JWT or one-time token is invalid, expired, or revoked."""

    code = "TOKEN_INVALID"
    http_status = 401


class ForbiddenError(DomainError):
    """Raised when the caller lacks permission for an action."""

    code = "FORBIDDEN"
    http_status = 403


class NotFoundError(DomainError):
    """Raised when a requested resource does not exist or is not visible."""

    code = "NOT_FOUND"
    http_status = 404


class ConflictError(DomainError):
    """Raised when an operation conflicts with existing state."""

    code = "CONFLICT"
    http_status = 409


class ValidationError(DomainError):
    """Raised when domain-level input validation fails."""

    code = "VALIDATION_ERROR"
    http_status = 422


class StateTransitionError(DomainError):
    """Raised when an invalid state machine transition is attempted."""

    code = "INVALID_STATE_TRANSITION"
    http_status = 409


class RateLimitExceededError(DomainError):
    """Raised when a rate limit is exceeded."""

    code = "RATE_LIMIT_EXCEEDED"
    http_status = 429


class ExtractionError(DomainError):
    """Raised when text extraction from a resume file fails."""

    code = "EXTRACTION_FAILED"
    http_status = 422


class LLMError(DomainError):
    """Base error for AI provider failures."""

    code = "LLM_ERROR"
    http_status = 502


class LLMUnavailable(LLMError):
    """Raised when the AI provider is unreachable or returns a service error."""

    code = "LLM_UNAVAILABLE"
    http_status = 503


class LLMTimeout(LLMError):
    """Raised when an AI provider call exceeds its timeout."""

    code = "LLM_TIMEOUT"
    http_status = 504


class LLMRefused(LLMError):
    """Raised when the AI provider refuses to fulfill the request."""

    code = "LLM_REFUSED"
    http_status = 422


class InvalidAIResponse(LLMError):
    """Raised when AI output fails schema or domain validation."""

    code = "INVALID_AI_RESPONSE"
    http_status = 502
