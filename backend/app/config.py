"""Application configuration loaded from environment variables."""

from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_DEV_SECRET = "dev-only-change-in-production-secret-key-32bytes"  # noqa: S105


class Settings(BaseSettings):
    """Centralized application settings."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = Field(default="development")
    database_url: str = Field(
        default="postgresql+asyncpg://interviewiq:interviewiq@localhost:5432/interviewiq"
    )
    jwt_secret: str = Field(default=_DEFAULT_DEV_SECRET)
    jwt_expire_minutes: int = Field(default=30, ge=1)
    cors_origins: str = Field(default="http://localhost:5173")
    require_email_verification: bool = Field(default=False)

    llm_provider: str = Field(default="fake")
    llm_api_key: str = Field(default="")
    llm_model: str = Field(default="gemini-3.5-flash-lite")
    llm_timeout_seconds: int = Field(default=30, ge=1)

    storage_dir: str = Field(default="./data/resumes")
    max_resume_mb: int = Field(default=5, ge=1)
    session_timeout_minutes: int = Field(default=60, ge=1)
    questions_per_session: int = Field(default=8, ge=1)
    eval_retry_interval_seconds: int = Field(default=120, ge=1)
    eval_max_attempts: int = Field(default=5, ge=1)
    eval_strong_threshold: float = Field(default=7.0, ge=0.0, le=10.0)
    eval_weak_threshold: float = Field(default=5.0, ge=0.0, le=10.0)

    login_max_failures: int = Field(default=5, ge=1)
    login_lock_minutes: int = Field(default=15, ge=1)
    rate_limit_auth_per_min: int = Field(default=10, ge=1)
    rate_limit_ai_per_hour: int = Field(default=30, ge=1)

    smtp_host: str = Field(default="")
    smtp_port: int = Field(default=587)
    smtp_user: str = Field(default="")
    smtp_password: str = Field(default="")
    smtp_from: str = Field(default="noreply@interviewiq.local")
    app_base_url: str = Field(default="http://localhost:5173")

    @model_validator(mode="after")
    def validate_production_secret(self) -> "Settings":
        """Refuse to start in production with an empty or default JWT secret."""
        if self.app_env.lower() == "production" and (
            not self.jwt_secret.strip() or self.jwt_secret == _DEFAULT_DEV_SECRET
        ):
            raise ValueError("JWT_SECRET must be set to a strong non-default value in production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
