"""Background asyncio loop for retrying pending evaluations and expiring stale sessions."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


async def run_maintenance_loop(
    retry_fn: Callable[[], Awaitable[int]],
    expire_fn: Callable[[], Awaitable[int]],
    interval_seconds: int,
) -> None:
    """Periodically retry pending evaluations and expire stale sessions."""
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            await retry_fn()
            await expire_fn()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.warning("Maintenance loop iteration failed: %s", type(exc).__name__)
