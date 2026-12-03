"""Resume text extraction port."""

from typing import Protocol


class ResumeTextExtractor(Protocol):
    """Extracts plain text from uploaded resume bytes."""

    def extract(self, content: bytes, mime_type: str) -> str:
        """Extract text from resume bytes or raise ExtractionError."""
        ...
