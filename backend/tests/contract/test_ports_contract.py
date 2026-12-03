"""Contract test suites for domain ports and their concrete/fake adapters."""

from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pytest
from app.domain.enums import Role
from app.domain.errors import NotFoundError, TokenInvalidError
from app.domain.ports.email_sender import EmailMessage
from app.infrastructure.bot.noop_bot import NoopBotVerifier
from app.infrastructure.clock import FixedClock
from app.infrastructure.email.senders import ConsoleEmailSender
from app.infrastructure.llm.fake_client import FakeLLMClient
from app.infrastructure.security.bcrypt_hasher import BcryptPasswordHasher
from app.infrastructure.security.jwt_service import JwtTokenService
from app.infrastructure.speech.stub_speech import NotImplementedSpeechToText
from app.infrastructure.storage.local_storage import LocalFileStorage


def test_password_hasher_contract() -> None:
    hasher = BcryptPasswordHasher()
    hashed = hasher.hash("Secret123")
    assert hashed != "Secret123"
    assert hasher.verify("Secret123", hashed) is True
    assert hasher.verify("Wrong123", hashed) is False


def test_token_service_contract() -> None:
    clock = FixedClock(datetime.now(UTC))
    svc = JwtTokenService("test-secret-key-minimum-32-bytes-long", 30, clock)
    uid = uuid4()
    token = svc.issue(uid, Role.CANDIDATE)
    payload = svc.decode(token)
    assert payload.user_id == uid
    assert payload.role == Role.CANDIDATE
    assert payload.jti
    with pytest.raises(TokenInvalidError):
        svc.decode("invalid.jwt.token")


async def test_file_storage_contract(tmp_path: Path) -> None:
    storage = LocalFileStorage(str(tmp_path))
    await storage.save("sample.pdf", b"%PDF-1.4 test")
    assert await storage.read("sample.pdf") == b"%PDF-1.4 test"
    await storage.delete("sample.pdf")
    with pytest.raises(NotFoundError):
        await storage.read("sample.pdf")


async def test_email_bot_speech_and_fake_llm_contracts() -> None:
    sender = ConsoleEmailSender()
    await sender.send(EmailMessage("a@b.com", "Hi", "Body"))
    assert len(sender.sent) == 1

    bot = NoopBotVerifier()
    assert await bot.verify(None, "127.0.0.1") is True

    stt = NotImplementedSpeechToText()
    with pytest.raises(NotImplementedError):
        await stt.transcribe(b"audio", "audio/wav")

    llm = FakeLLMClient()
    raw = await llm.complete("Task: question_generation", "Topic: SQL")
    assert "text" in raw
