"""Repository for persistent audit events."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import AuditEvent


class AuditEventRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, event: AuditEvent) -> AuditEvent:
        self.db.add(event)
        self.db.flush()
        return event

    def list_for_entity(self, entity_type: str, entity_id: str) -> list[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(AuditEvent.entity_type == entity_type, AuditEvent.entity_id == entity_id)
            .order_by(AuditEvent.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())

    def list_for_verification_timeline(
        self, verification_id: str, delivery_ids: list[str]
    ) -> list[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(
                ((AuditEvent.entity_type == "verification") & (AuditEvent.entity_id == verification_id))
                | (
                    (AuditEvent.entity_type == "webhook_delivery")
                    & (AuditEvent.entity_id.in_(delivery_ids or ["__none__"]))
                )
            )
            .order_by(AuditEvent.created_at.asc())
        )
        return list(self.db.scalars(stmt).all())
