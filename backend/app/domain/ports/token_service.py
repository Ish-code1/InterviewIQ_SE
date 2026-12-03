"""Token issuance and verification port."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.domain.enums import Role


@dataclass(frozen=True)
class TokenPayload:
    """Decoded JWT claims."""

    user_id: UUID
    role: Role
    jti: str
    expires_at_ts: int


class TokenService(Protocol):
    """Issues and decodes access tokens."""

    def issue(self, user_id: UUID, role: Role) -> str:
        """Issue a signed access token for the user."""
        ...

    def decode(self, token: str) -> TokenPayload:
        """Decode and validate an access token."""
        ...
