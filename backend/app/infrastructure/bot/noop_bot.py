"""No-op bot verifier adapter."""


class NoopBotVerifier:
    """Default bot verifier that allows requests through."""

    async def verify(self, token: str | None, remote_ip: str | None) -> bool:
        """Accept all requests when CAPTCHA is not configured."""
        _ = (token, remote_ip)
        return True
