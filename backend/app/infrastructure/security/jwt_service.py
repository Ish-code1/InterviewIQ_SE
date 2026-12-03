"""JWT HS256 token service adapter."""

from datetime import timedelta
from uuid import UUID, uuid4

import jwt
from app.domain.enums import Role
from app.domain.errors import TokenInvalidError
from app.domain.ports.clock import Clock
from app.domain.ports.token_service import TokenPayload


class JwtTokenService:
    """Issues and validates HS256 JWT access tokens."""

    def __init__(self, secret: str, expire_minutes: int, clock: Clock) -> None:
        self._secret = secret
        self._expire_minutes = expire_minutes
        self._clock = clock

    def issue(self, user_id: UUID, role: Role) -> str:
        """Issue a signed JWT with jti and expiration."""
        now = self._clock.now()
        exp = now + timedelta(minutes=self._expire_minutes)
        payload = {
            "sub": str(user_id),
            "role": role.value,
            "jti": str(uuid4()),
            "iat": int(now.timestamp()),
            "exp": int(exp.timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm="HS256")

    def decode(self, token: str) -> TokenPayload:
        """Decode and validate a JWT access token."""
        try:
            data = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                options={"require": ["sub", "role", "jti", "exp"]},
            )
            return TokenPayload(
                user_id=UUID(str(data["sub"])),
                role=Role(str(data["role"])),
                jti=str(data["jti"]),
                expires_at_ts=int(data["exp"]),
            )
        except (jwt.PyJWTError, ValueError, KeyError) as exc:
            raise TokenInvalidError("Invalid or expired access token") from exc
