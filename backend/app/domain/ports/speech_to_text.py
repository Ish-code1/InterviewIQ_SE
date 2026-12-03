"""Speech-to-text port (M6 stub only)."""

from typing import Protocol


class SpeechToText(Protocol):
    """Transcribes spoken audio into text."""

    async def transcribe(self, audio_bytes: bytes, mime_type: str) -> str:
        """Transcribe audio bytes to text."""
        ...
