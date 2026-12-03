"""Clock port for deterministic time access."""

from datetime import datetime
from typing import Protocol


class Clock(Protocol):
    """Provides current UTC timestamp."""

    def now(self) -> datetime:
        """Return current timezone-aware UTC datetime."""
        ...
