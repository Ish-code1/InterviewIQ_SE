"""Gemini multimodal SpeechToText adapter (SDK isolated in infrastructure/llm)."""

import asyncio

from app.domain.errors import LLMRefused, LLMTimeout, LLMUnavailable
from google import genai
from google.genai import errors as genai_errors
from google.genai import types as genai_types


class GeminiSpeechToText:
    """Transcribes audio bytes using Gemini multimodal generate_content."""

    def __init__(self, api_key: str, model: str) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def transcribe(self, audio_bytes: bytes, mime_type: str) -> str:
        """Transcribe spoken audio bytes to plain text."""
        part = genai_types.Part.from_bytes(data=audio_bytes, mime_type=mime_type)
        prompt = "Transcribe the spoken interview answer verbatim. Return only the transcript text."
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(
                    model=self._model,
                    contents=[prompt, part],
                ),
                timeout=30,
            )
        except TimeoutError as exc:
            raise LLMTimeout("Audio transcription timed out") from exc
        except genai_errors.APIError as exc:
            raise LLMUnavailable("Audio transcription service error") from exc
        text = getattr(response, "text", None)
        if not text:
            raise LLMRefused("No speech detected in audio")
        return str(text).strip()
