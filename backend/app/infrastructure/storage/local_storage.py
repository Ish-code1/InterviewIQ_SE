"""Local disk file storage adapter."""

from pathlib import Path

from app.domain.errors import NotFoundError


class LocalFileStorage:
    """Stores uploaded files in a non-executable local directory using safe keys."""

    def __init__(self, base_dir: str) -> None:
        self._base_dir = Path(base_dir).resolve()
        self._base_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_key(self, key: str) -> Path:
        safe_name = Path(key).name
        if not safe_name or safe_name != key:
            raise ValueError("Invalid storage key")
        target = (self._base_dir / safe_name).resolve()
        if target.parent != self._base_dir:
            raise ValueError("Path traversal detected")
        return target

    async def save(self, key: str, content: bytes) -> None:
        """Write bytes to local storage."""
        path = self._resolve_key(key)
        path.write_bytes(content)

    async def read(self, key: str) -> bytes:
        """Read bytes from local storage."""
        path = self._resolve_key(key)
        if not path.exists():
            raise NotFoundError("Stored file not found")
        return path.read_bytes()

    async def delete(self, key: str) -> None:
        """Delete file from local storage if present."""
        path = self._resolve_key(key)
        if path.exists():
            path.unlink()
