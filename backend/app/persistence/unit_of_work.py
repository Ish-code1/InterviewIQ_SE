"""SQLAlchemy Unit of Work implementation."""

from types import TracebackType
from typing import Self

from app.persistence.repositories.evaluation_repo import (
    SqlAlchemyAuditRepository,
    SqlAlchemyEvaluationRepository,
)
from app.persistence.repositories.interview_repo import SqlAlchemyInterviewRepository
from app.persistence.repositories.question_repo import (
    SqlAlchemyCategoryRepository,
    SqlAlchemyQuestionReportRepository,
    SqlAlchemyQuestionRepository,
)
from app.persistence.repositories.resume_repo import SqlAlchemyResumeRepository
from app.persistence.repositories.user_repo import (
    SqlAlchemyProfileRepository,
    SqlAlchemyTokenRepository,
    SqlAlchemyUserRepository,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


class SqlAlchemyUnitOfWork:
    """Manages a single async SQLAlchemy transaction per use case."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> Self:
        """Open a session and bind repositories."""
        session = self._session_factory()
        self._session = session
        self.users = SqlAlchemyUserRepository(session)
        self.tokens = SqlAlchemyTokenRepository(session)
        self.profiles = SqlAlchemyProfileRepository(session)
        self.resumes = SqlAlchemyResumeRepository(session)
        self.categories = SqlAlchemyCategoryRepository(session)
        self.questions = SqlAlchemyQuestionRepository(session)
        self.reports = SqlAlchemyQuestionReportRepository(session)
        self.interviews = SqlAlchemyInterviewRepository(session)
        self.evaluations = SqlAlchemyEvaluationRepository(session)
        self.audit = SqlAlchemyAuditRepository(session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        """Commit on success or roll back on error, then close the session."""
        if self._session is None:
            return
        try:
            if exc_type is None:
                await self._session.commit()
            else:
                await self._session.rollback()
        finally:
            await self._session.close()
            self._session = None
