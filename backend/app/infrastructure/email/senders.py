"""Console and SMTP email sender adapters."""

import logging
import smtplib
from email.message import EmailMessage as StdEmailMessage

from app.domain.ports.email_sender import EmailMessage

logger = logging.getLogger(__name__)


class ConsoleEmailSender:
    """Development email sender that logs delivery without leaking tokens."""

    def __init__(self) -> None:
        self.sent: list[EmailMessage] = []

    async def send(self, message: EmailMessage) -> None:
        """Record email delivery for local development and tests."""
        self.sent.append(message)
        logger.info("Email queued for delivery (subject=%s)", message.subject)


class SmtpEmailSender:
    """SMTP email sender adapter."""

    def __init__(
        self,
        host: str,
        port: int,
        user: str,
        password: str,
        from_email: str,
    ) -> None:
        self._host = host
        self._port = port
        self._user = user
        self._password = password
        self._from_email = from_email

    async def send(self, message: EmailMessage) -> None:
        """Send email via SMTP server."""
        msg = StdEmailMessage()
        msg["Subject"] = message.subject
        msg["From"] = self._from_email
        msg["To"] = message.to_email
        msg.set_content(message.body_text)
        with smtplib.SMTP(self._host, self._port, timeout=10) as server:
            server.starttls()
            if self._user:
                server.login(self._user, self._password)
            server.send_message(msg)
