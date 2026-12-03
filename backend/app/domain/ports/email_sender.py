"""Email sending port."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class EmailMessage:
    """Outbound email payload."""

    to_email: str
    subject: str
    body_text: str


class EmailSender(Protocol):
    """Dispatches transactional emails."""

    async def send(self, message: EmailMessage) -> None:
        """Send an email message."""
        ...
