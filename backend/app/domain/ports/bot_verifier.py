"""Bot/CAPTCHA verification port."""

from typing import Protocol


class BotVerifier(Protocol):
    """Verifies anti-bot challenge tokens."""

    async def verify(self, token: str | None, remote_ip: str | None) -> bool:
        """Return True if the request passes bot verification."""
        ...
