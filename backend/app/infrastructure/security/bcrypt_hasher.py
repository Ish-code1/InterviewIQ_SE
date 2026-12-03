"""Bcrypt password hashing adapter."""

import bcrypt


class BcryptPasswordHasher:
    """Hashes and verifies passwords using bcrypt."""

    def hash(self, password: str) -> str:
        """Hash a plain-text password."""
        salt = bcrypt.gensalt()
        return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")

    def verify(self, password: str, password_hash: str) -> bool:
        """Verify a plain-text password against a bcrypt hash."""
        try:
            return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
        except ValueError:
            return False
