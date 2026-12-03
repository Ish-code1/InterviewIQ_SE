"""Centralized LLM gateway with retries, timeout, JSON parsing, and call logging."""

import asyncio
import json
import time
from collections.abc import Callable
from typing import Any
from uuid import uuid4

from app.domain.entities import AICallLog
from app.domain.enums import AICallStatus
from app.domain.errors import InvalidAIResponse, LLMRefused, LLMTimeout, LLMUnavailable
from app.domain.ports.clock import Clock
from app.domain.ports.llm_client import LLMClient
from app.domain.ports.unit_of_work import UnitOfWork


class LLMGateway:
    """Single gateway for all LLM calls with retry, timeout, and audit logging."""

    def __init__(
        self,
        client: LLMClient,
        uow_factory: Callable[[], UnitOfWork],
        clock: Clock,
        timeout_s: int = 30,
    ) -> None:
        self._client = client
        self._uow_factory = uow_factory
        self._clock = clock
        self._timeout_s = timeout_s

    async def call_json(
        self,
        feature: str,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
    ) -> dict[str, Any]:
        """Execute an LLM call with up to 2 retries and parse strict JSON."""
        started = time.monotonic()
        status = AICallStatus.OK
        err_summary: str | None = None
        try:
            raw = await self._execute_with_retry(system, user, max_tokens)
            parsed = _parse_json_object(raw)
            return parsed
        except LLMTimeout as exc:
            status, err_summary = AICallStatus.TIMEOUT, type(exc).__name__
            raise
        except InvalidAIResponse as exc:
            status, err_summary = AICallStatus.INVALID, type(exc).__name__
            raise
        except (LLMUnavailable, LLMRefused) as exc:
            status, err_summary = AICallStatus.ERROR, type(exc).__name__
            raise
        finally:
            latency_ms = int((time.monotonic() - started) * 1000)
            await self._record_call(feature, status, latency_ms, err_summary)

    async def _execute_with_retry(self, system: str, user: str, max_tokens: int) -> str:
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                return await asyncio.wait_for(
                    self._client.complete(
                        system, user, max_tokens=max_tokens, timeout_s=self._timeout_s
                    ),
                    timeout=self._timeout_s + 1,
                )
            except (LLMUnavailable, LLMTimeout, TimeoutError) as exc:
                last_exc = (
                    LLMTimeout("LLM request timed out") if isinstance(exc, TimeoutError) else exc
                )
                if attempt < 2:
                    await asyncio.sleep(0.1 * (2**attempt))
        assert last_exc is not None
        raise last_exc

    async def _record_call(
        self, feature: str, status: AICallStatus, latency_ms: int, error_summary: str | None
    ) -> None:
        entry = AICallLog(
            id=uuid4(),
            feature=feature,
            status=status,
            latency_ms=latency_ms,
            error_summary=error_summary,
            created_at=self._clock.now(),
        )
        async with self._uow_factory() as uow:
            await uow.audit.log_ai_call(entry)


def _parse_json_object(raw: str) -> dict[str, Any]:
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise InvalidAIResponse("LLM returned malformed JSON") from exc
    if not isinstance(data, dict):
        raise InvalidAIResponse("LLM response must be a JSON object")
    return data
