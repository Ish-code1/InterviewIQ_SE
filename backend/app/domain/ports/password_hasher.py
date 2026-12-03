"""Password hashing port."""

from typing import Protocol


class PasswordHasher(Protocol):
    """Hashes and verifies plain-text passwords."""

    def hash(self, password: str) -> str:
        """Return a secure hash for the given password."""
        ...

    def verify(self, password: str, password_hash: str) -> bool:
        """Return True if password matches the stored hash."""
        ...
