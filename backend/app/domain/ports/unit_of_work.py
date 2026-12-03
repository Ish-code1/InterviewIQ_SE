"""Unit of Work port for transactional service boundaries."""

from types import TracebackType
from typing import Protocol, Self

from app.domain.ports.repositories import (
    AuditRepository,
    CategoryRepository,
    EvaluationRepository,
    InterviewRepository,
    ProfileRepository,
    QuestionReportRepository,
    QuestionRepository,
    ResumeRepository,
    TokenRepository,
    UserRepository,
)


class UnitOfWork(Protocol):
    """Transactional boundary exposing repositories."""

    @property
    def users(self) -> UserRepository: ...
    @property
    def tokens(self) -> TokenRepository: ...
    @property
    def profiles(self) -> ProfileRepository: ...
    @property
    def resumes(self) -> ResumeRepository: ...
    @property
    def categories(self) -> CategoryRepository: ...
    @property
    def questions(self) -> QuestionRepository: ...
    @property
    def reports(self) -> QuestionReportRepository: ...
    @property
    def interviews(self) -> InterviewRepository: ...
    @property
    def evaluations(self) -> EvaluationRepository: ...
    @property
    def audit(self) -> AuditRepository: ...

    async def __aenter__(self) -> Self: ...

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None: ...
