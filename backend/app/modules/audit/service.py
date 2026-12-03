"""Audit logging helper service for admin mutations."""

from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

from app.domain.entities import AuditLog
from app.domain.ports.clock import Clock
from app.domain.ports.unit_of_work import UnitOfWork


class AuditService:
    """Records and queries administrative audit trail entries."""

    def __init__(self, uow_factory: Callable[[], UnitOfWork], clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    async def record_in_uow(
        self,
        uow: UnitOfWork,
        admin_id: UUID,
        action: str,
        target: tuple[str, str],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Record an admin action within an active UnitOfWork transaction."""
        target_type, target_id = target
        await uow.audit.log_admin_action(
            AuditLog(
                id=uuid4(),
                admin_id=admin_id,
                action=action,
                target_type=target_type,
                target_id=target_id,
                metadata=metadata or {},
                created_at=self._clock.now(),
            )
        )

    async def list_logs(self, page: int, page_size: int) -> tuple[list[AuditLog], int]:
        """List audit logs with pagination."""
        async with self._uow_factory() as uow:
            return await uow.audit.list_audit_logs(page, page_size)
