"""Composition root wiring application dependencies and services."""

from collections.abc import Callable

from app.api.rate_limit import SlidingWindowRateLimiter
from app.config import Settings, get_settings
from app.domain.ports.clock import Clock
from app.domain.ports.email_sender import EmailSender
from app.domain.ports.llm_client import LLMClient
from app.domain.ports.speech_to_text import SpeechToText
from app.domain.ports.unit_of_work import UnitOfWork
from app.infrastructure.bot.noop_bot import NoopBotVerifier
from app.infrastructure.clock import SystemClock
from app.infrastructure.email.senders import ConsoleEmailSender, SmtpEmailSender
from app.infrastructure.llm.adapters import (
    LLMAnswerEvaluator,
    LLMQuestionGenerator,
    LLMResumeAnalyzer,
)
from app.infrastructure.llm.fake_client import FakeLLMClient
from app.infrastructure.llm.gateway import LLMGateway
from app.infrastructure.llm.gemini_client import GeminiLLMClient
from app.infrastructure.llm.speech_client import GeminiSpeechToText
from app.infrastructure.security.bcrypt_hasher import BcryptPasswordHasher
from app.infrastructure.security.jwt_service import JwtTokenService
from app.infrastructure.speech.stub_speech import FakeSpeechToText
from app.infrastructure.storage.local_storage import LocalFileStorage
from app.infrastructure.text_extraction.extractors import CompositeResumeTextExtractor
from app.modules.admin.service import AdminService
from app.modules.audit.service import AuditService
from app.modules.auth.service import AuthConfig, AuthDeps, AuthService
from app.modules.dashboard.service import DashboardService
from app.modules.evaluation.service import EvaluationConfig, EvaluationService
from app.modules.interview.service import InterviewConfig, InterviewService
from app.modules.profile.service import ProfileService
from app.modules.question_bank.service import QuestionBankService
from app.modules.question_generation.service import QuestionGenerationService
from app.modules.resume.service import ResumeDeps, ResumeService
from app.persistence.database import create_engine, create_session_factory
from app.persistence.unit_of_work import SqlAlchemyUnitOfWork
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker


def _build_llm_client(settings: Settings) -> LLMClient:
    if settings.llm_provider.lower() == "gemini" and settings.llm_api_key:
        return GeminiLLMClient(api_key=settings.llm_api_key, model=settings.llm_model)
    return FakeLLMClient()


def _build_speech_to_text(settings: Settings) -> SpeechToText:
    if settings.llm_provider.lower() == "gemini" and settings.llm_api_key:
        return GeminiSpeechToText(api_key=settings.llm_api_key, model=settings.llm_model)
    return FakeSpeechToText()


def _build_email_sender(settings: Settings) -> EmailSender:
    if settings.smtp_host:
        return SmtpEmailSender(
            host=settings.smtp_host,
            port=settings.smtp_port,
            user=settings.smtp_user,
            password=settings.smtp_password,
            from_email=settings.smtp_from,
        )
    return ConsoleEmailSender()


class Container:
    """Holds wired application infrastructure and service instances."""

    def __init__(
        self,
        settings: Settings,
        clock: Clock | None = None,
        llm_client: LLMClient | None = None,
    ) -> None:
        self.settings = settings
        self.clock: Clock = clock or SystemClock()
        self.engine: AsyncEngine = create_engine(settings.database_url)
        self.session_factory: async_sessionmaker[AsyncSession] = create_session_factory(
            self.engine
        )
        self.uow_factory: Callable[[], UnitOfWork] = lambda: SqlAlchemyUnitOfWork(
            self.session_factory
        )
        self.rate_limiter = SlidingWindowRateLimiter(self.clock)
        self.email_sender = _build_email_sender(settings)
        self.storage = LocalFileStorage(settings.storage_dir)
        self.speech_to_text: SpeechToText = _build_speech_to_text(settings)
        self.llm_client: LLMClient = llm_client or _build_llm_client(settings)
        self._wire_services(settings)

    def _wire_services(self, settings: Settings) -> None:
        gateway = LLMGateway(
            self.llm_client,
            self.uow_factory,
            self.clock,
            timeout_s=settings.llm_timeout_seconds,
        )
        self._wire_core_services(settings, gateway)
        self._wire_interview_services(settings, gateway)

    def _wire_core_services(self, settings: Settings, gateway: LLMGateway) -> None:
        self.auth_service = AuthService(
            AuthDeps(
                uow_factory=self.uow_factory,
                hasher=BcryptPasswordHasher(),
                tokens=JwtTokenService(
                    settings.jwt_secret, settings.jwt_expire_minutes, self.clock
                ),
                email_sender=self.email_sender,
                bot_verifier=NoopBotVerifier(),
                clock=self.clock,
                config=AuthConfig(
                    require_email_verification=settings.require_email_verification,
                    login_max_failures=settings.login_max_failures,
                    login_lock_minutes=settings.login_lock_minutes,
                    app_base_url=settings.app_base_url,
                ),
            )
        )
        self.profile_service = ProfileService(self.uow_factory, self.storage, self.clock)
        self.resume_service = ResumeService(
            ResumeDeps(
                uow_factory=self.uow_factory,
                storage=self.storage,
                extractor=CompositeResumeTextExtractor(),
                analyzer=LLMResumeAnalyzer(gateway),
                clock=self.clock,
                max_resume_mb=settings.max_resume_mb,
            )
        )
        self.question_bank_service = QuestionBankService(self.uow_factory, self.clock)

    def _wire_interview_services(self, settings: Settings, gateway: LLMGateway) -> None:
        self.question_gen_service = QuestionGenerationService(
            LLMQuestionGenerator(gateway), self.question_bank_service
        )
        self.evaluation_service = EvaluationService(
            self.uow_factory,
            LLMAnswerEvaluator(gateway),
            self.clock,
            EvaluationConfig(
                max_attempts=settings.eval_max_attempts,
                strong_threshold=settings.eval_strong_threshold,
                weak_threshold=settings.eval_weak_threshold,
            ),
        )
        self.interview_service = InterviewService(
            self.uow_factory,
            self.question_gen_service,
            self.evaluation_service,
            self.clock,
            InterviewConfig(
                questions_per_session=settings.questions_per_session,
                session_timeout_minutes=settings.session_timeout_minutes,
                strong_threshold=settings.eval_strong_threshold,
                weak_threshold=settings.eval_weak_threshold,
            ),
        )
        self.dashboard_service = DashboardService(self.uow_factory)
        self.audit_service = AuditService(self.uow_factory, self.clock)
        self.admin_service = AdminService(self.uow_factory, self.audit_service, self.clock)

    async def dispose(self) -> None:
        """Release database engine connections."""
        await self.engine.dispose()


def build_container(settings: Settings | None = None) -> Container:
    """Build default application container from settings."""
    return Container(settings or get_settings())
