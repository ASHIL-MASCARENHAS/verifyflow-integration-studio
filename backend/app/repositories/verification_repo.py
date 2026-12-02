"""Repository for verification request queries and persistence."""
from __future__ import annotations

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models.entities import VerificationRequest


class VerificationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_id(self, request_id: str) -> VerificationRequest | None:
        return self.db.get(VerificationRequest, request_id)

    def get_by_id_for_client(self, request_id: str, client_id: str) -> VerificationRequest | None:
        stmt = select(VerificationRequest).where(
            VerificationRequest.id == request_id,
            VerificationRequest.client_id == client_id,
        )
        return self.db.scalar(stmt)

    def get_by_idempotency_key(self, client_id: str, idempotency_key: str) -> VerificationRequest | None:
        stmt = select(VerificationRequest).where(
            VerificationRequest.client_id == client_id,
            VerificationRequest.idempotency_key == idempotency_key,
        )
        return self.db.scalar(stmt)

    def list_for_client(
        self,
        client_id: str,
        *,
        search: str | None = None,
        status: str | None = None,
        decision: str | None = None,
        simulated_risk: str | None = None,
        country_code: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[VerificationRequest], int]:
        filters = [VerificationRequest.client_id == client_id]
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    VerificationRequest.id.ilike(pattern),
                    VerificationRequest.customer_reference.ilike(pattern),
                    VerificationRequest.idempotency_key.ilike(pattern),
                )
            )
        if status:
            filters.append(VerificationRequest.status == status)
        if decision:
            filters.append(VerificationRequest.decision == decision)
        if simulated_risk:
            filters.append(VerificationRequest.simulated_risk == simulated_risk)
        if country_code:
            filters.append(VerificationRequest.country_code == country_code.upper())

        count_stmt = select(func.count()).select_from(VerificationRequest).where(*filters)
        total = int(self.db.scalar(count_stmt) or 0)

        stmt = (
            select(VerificationRequest)
            .where(*filters)
            .order_by(VerificationRequest.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self.db.scalars(stmt).all())
        return items, total

    def create(self, verification: VerificationRequest) -> VerificationRequest:
        self.db.add(verification)
        self.db.flush()
        return verification
