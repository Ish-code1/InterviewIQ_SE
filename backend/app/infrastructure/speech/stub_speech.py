"""Stub and fake speech-to-text adapters."""


class NotImplementedSpeechToText:
    """Placeholder SpeechToText adapter for unconfigured environments."""

    async def transcribe(self, audio_bytes: bytes, mime_type: str) -> str:
        """Raise NotImplementedError for unconfigured speech-to-text."""
        _ = (audio_bytes, mime_type)
        raise NotImplementedError("Speech-to-text is not yet implemented")


class FakeSpeechToText:
    """Local development SpeechToText adapter when LLM_PROVIDER=fake."""

    async def transcribe(self, audio_bytes: bytes, mime_type: str) -> str:
        """Return a deterministic placeholder transcript for local fake mode."""
        _ = mime_type
        if not audio_bytes:
            return ""
        return "Sample voice answer transcribed in local fake mode."
