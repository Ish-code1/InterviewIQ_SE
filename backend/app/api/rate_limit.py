"""Sliding-window in-memory rate limiter for auth and AI endpoints."""

from collections import defaultdict, deque

from app.domain.errors import RateLimitExceededError
from app.domain.ports.clock import Clock


class SlidingWindowRateLimiter:
    """Tracks request timestamps per key in a sliding window."""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int) -> None:
        """Raise RateLimitExceededError if key exceeds limit within window."""
        now = self._clock.now().timestamp()
        cutoff = now - window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise RateLimitExceededError("Too many requests; please try again later")
        bucket.append(now)
