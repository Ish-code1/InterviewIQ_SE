"""Binary file storage port."""

from typing import Protocol


class FileStorage(Protocol):
    """Stores, reads, and deletes uploaded resume files."""

    async def save(self, key: str, content: bytes) -> None:
        """Persist raw bytes under the given storage key."""
        ...

    async def read(self, key: str) -> bytes:
        """Read raw bytes for the given storage key."""
        ...

    async def delete(self, key: str) -> None:
        """Delete the stored object if it exists."""
        ...
