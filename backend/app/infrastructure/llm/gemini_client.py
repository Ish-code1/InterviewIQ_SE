"""Google Gemini LLM client adapter (SDK isolated here)."""

import asyncio

from app.domain.errors import LLMRefused, LLMTimeout, LLMUnavailable
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types


class GeminiLLMClient:
    """Async Gemini adapter implementing LLMClient port."""

    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
        timeout_s: int = 30,
    ) -> str:
        """Execute async Gemini completion requesting JSON output."""
        config = genai_types.GenerateContentConfig(
            system_instruction=system,
            max_output_tokens=max_tokens,
            response_mime_type="application/json",
            temperature=0.3,
        )
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=self._model,
                    contents=user,
                    config=config,
                ),
                timeout=timeout_s,
            )
        except TimeoutError as exc:
            raise LLMTimeout("Gemini request timed out") from exc
        except genai_errors.APIError as exc:
            if getattr(exc, "code", None) in (400, 403):
                raise LLMRefused("Gemini refused the request") from exc
            raise LLMUnavailable("Gemini service error") from exc
        except Exception as exc:
            raise LLMUnavailable("Gemini client failure") from exc

        text = getattr(response, "text", None)
        if not text:
            raise LLMRefused("Gemini returned an empty response")
        return str(text)
