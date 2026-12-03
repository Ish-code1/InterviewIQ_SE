"""Low-level LLM client port."""

from typing import Protocol


class LLMClient(Protocol):
    """Executes raw text/JSON completion against an LLM provider."""

    async def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
        timeout_s: int = 30,
    ) -> str:
        """Return raw JSON string response from the LLM."""
        ...
