"""Repository for webhook deliveries and delivery attempts."""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.entities import DeliveryAttempt, VerificationRequest, WebhookDelivery


class WebhookDeliveryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, delivery_id: str) -> WebhookDelivery | None:
        stmt = (
            select(WebhookDelivery)
            .options(selectinload(WebhookDelivery.attempts))
            .where(WebhookDelivery.id == delivery_id)
        )
        return self.db.scalar(stmt)

    def get_by_id_for_client(self, delivery_id: str, client_id: str) -> WebhookDelivery | None:
        stmt = (
            select(WebhookDelivery)
            .join(VerificationRequest, WebhookDelivery.verification_id == VerificationRequest.id)
            .options(selectinload(WebhookDelivery.attempts))
            .where(
                WebhookDelivery.id == delivery_id,
                VerificationRequest.client_id == client_id,
            )
        )
        return self.db.scalar(stmt)

    def list_for_client(
        self,
        client_id: str,
        *,
        status: str | None = None,
        verification_id: str | None = None,
        error_classification: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[WebhookDelivery], int]:
        filters = [VerificationRequest.client_id == client_id]
        if status:
            filters.append(WebhookDelivery.status == status)
        if verification_id:
            filters.append(WebhookDelivery.verification_id == verification_id)
        if error_classification:
            filters.append(WebhookDelivery.last_error_classification == error_classification)

        count_stmt = (
            select(func.count())
            .select_from(WebhookDelivery)
            .join(VerificationRequest, WebhookDelivery.verification_id == VerificationRequest.id)
            .where(*filters)
        )
        total = int(self.db.scalar(count_stmt) or 0)

        stmt = (
            select(WebhookDelivery)
            .join(VerificationRequest, WebhookDelivery.verification_id == VerificationRequest.id)
            .options(selectinload(WebhookDelivery.attempts))
            .where(*filters)
            .order_by(WebhookDelivery.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def list_due_retries(self, now: datetime, limit: int = 20) -> list[WebhookDelivery]:
        stmt = (
            select(WebhookDelivery)
            .where(
                WebhookDelivery.status == "retrying",
                WebhookDelivery.next_retry_at.is_not(None),
                WebhookDelivery.next_retry_at <= now,
            )
            .order_by(WebhookDelivery.next_retry_at.asc())
            .limit(limit)
        )
        return list(self.db.scalars(stmt).all())

    def create(self, delivery: WebhookDelivery) -> WebhookDelivery:
        self.db.add(delivery)
        self.db.flush()
        return delivery

    def add_attempt(self, attempt: DeliveryAttempt) -> DeliveryAttempt:
        self.db.add(attempt)
        self.db.flush()
        return attempt
