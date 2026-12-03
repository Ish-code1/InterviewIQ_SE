"""Clock adapter implementations."""

from datetime import UTC, datetime


class SystemClock:
    """Production clock returning current UTC time."""

    def now(self) -> datetime:
        """Return current timezone-aware UTC datetime."""
        return datetime.now(UTC)


class FixedClock:
    """Deterministic clock for unit and integration tests."""

    def __init__(self, current: datetime) -> None:
        self._current = current if current.tzinfo else current.replace(tzinfo=UTC)

    def now(self) -> datetime:
        """Return configured fixed UTC datetime."""
        return self._current

    def set(self, new_time: datetime) -> None:
        """Update the fixed UTC datetime."""
        self._current = new_time if new_time.tzinfo else new_time.replace(tzinfo=UTC)
