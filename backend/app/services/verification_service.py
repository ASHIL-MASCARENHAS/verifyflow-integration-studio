"""Verification orchestration service: idempotency, persistence, and async processing."""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import IdempotencyConflictError, NotFoundError
from app.core.logging import correlation_id_var
from app.core.security import compute_request_hash
from app.db.session import SessionLocal
from app.models.entities import ApiClient, AuditEvent, VerificationRequest
from app.repositories.audit_repo import AuditEventRepository
from app.repositories.verification_repo import VerificationRepository
from app.schemas.verification import VerificationCreate
from app.services.decision_engine import evaluate_simulated_risk
from app.services.webhook_service import WebhookService

logger = logging.getLogger("verifyflow.verifications")


class VerificationService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = VerificationRepository(db)
        self.audit_repo = AuditEventRepository(db)

    def create_verification(
        self,
        *,
        client: ApiClient,
        payload: VerificationCreate,
        idempotency_key: str,
        correlation_id: str,
    ) -> tuple[VerificationRequest, bool]:
        """Create a verification request or replay an existing idempotent submission."""
        payload_dict = payload.model_dump(mode="json")
        request_hash = compute_request_hash(payload_dict)

        existing = self.repo.get_by_idempotency_key(client.id, idempotency_key)
        if existing is not None:
            if existing.request_hash != request_hash:
                raise IdempotencyConflictError(idempotency_key)
            return existing, True

        verification = VerificationRequest(
            id=f"vrf_{uuid.uuid4().hex[:12]}",
            client_id=client.id,
            idempotency_key=idempotency_key,
            request_hash=request_hash,
            customer_reference=payload.customer_reference,
            document_type=payload.document_type,
            country_code=payload.country_code,
            webhook_url=str(payload.webhook_url),
            simulated_risk=payload.simulated_risk,
            synthetic_metadata=payload.synthetic_metadata,
            status="accepted",
            correlation_id=correlation_id,
        )
        self.repo.create(verification)
        self.audit_repo.add(
            AuditEvent(
                id=f"evt_{uuid.uuid4().hex[:12]}",
                entity_type="verification",
                entity_id=verification.id,
                event_type="verification.accepted",
                actor=client.id,
                correlation_id=correlation_id,
                details={
                    "customer_reference": verification.customer_reference,
                    "document_type": verification.document_type,
                    "country_code": verification.country_code,
                    "simulated_risk": verification.simulated_risk,
                    "idempotency_key": idempotency_key,
                },
            )
        )
        self.db.commit()
        self.db.refresh(verification)
        return verification, False

    def get_verification(self, request_id: str, client_id: str) -> VerificationRequest:
        record = self.repo.get_by_id_for_client(request_id, client_id)
        if record is None:
            raise NotFoundError("Verification", request_id)
        return record

    def get_timeline(self, request_id: str, client_id: str) -> list[AuditEvent]:
        record = self.get_verification(request_id, client_id)
        delivery_ids = [d.id for d in record.deliveries]
        return self.audit_repo.list_for_verification_timeline(record.id, delivery_ids)


async def process_verification_async(
    verification_id: str,
    *,
    db_session: Session | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> None:
    """Execute simulated async decisioning and dispatch the signed webhook."""
    settings = get_settings()
    owns_session = db_session is None
    db = db_session if db_session is not None else SessionLocal()

    try:
        repo = VerificationRepository(db)
        audit_repo = AuditEventRepository(db)
        verification = repo.get_by_id(verification_id)
        if verification is None:
            logger.warning("Verification %s not found for async processing", verification_id)
            return

        token = correlation_id_var.set(verification.correlation_id)
        try:
            verification.status = "processing"
            audit_repo.add(
                AuditEvent(
                    id=f"evt_{uuid.uuid4().hex[:12]}",
                    entity_type="verification",
                    entity_id=verification.id,
                    event_type="verification.processing",
                    actor="worker",
                    correlation_id=verification.correlation_id,
                    details={"simulated_risk": verification.simulated_risk},
                )
            )
            db.commit()

            if settings.simulated_processing_delay_ms > 0:
                await asyncio.sleep(settings.simulated_processing_delay_ms / 1000.0)

            outcome = evaluate_simulated_risk(verification.simulated_risk)
            now = datetime.now(timezone.utc)
            verification.status = "completed"
            verification.decision = outcome.decision
            verification.confidence_band = outcome.confidence_band
            verification.decision_reason = outcome.reason
            verification.risk_signals = outcome.risk_signals
            verification.simulation_notice = outcome.simulation_notice
            verification.completed_at = now

            audit_repo.add(
                AuditEvent(
                    id=f"evt_{uuid.uuid4().hex[:12]}",
                    entity_type="verification",
                    entity_id=verification.id,
                    event_type="verification.completed",
                    actor="decision_simulator",
                    correlation_id=verification.correlation_id,
                    details={
                        "decision": outcome.decision,
                        "confidence_band": outcome.confidence_band,
                        "simulated": True,
                    },
                )
            )
            db.commit()
            db.refresh(verification)

            client = db.get(ApiClient, verification.client_id)
            if client is not None:
                webhook_service = WebhookService(db)
                delivery = webhook_service.create_delivery(verification, client)
                await webhook_service.dispatch_delivery(
                    delivery.id, actor="worker", http_client=http_client
                )
        finally:
            correlation_id_var.reset(token)
    finally:
        if owns_session:
            db.close()
