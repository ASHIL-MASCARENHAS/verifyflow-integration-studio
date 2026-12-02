"""Outbound webhook signing, HTTPX dispatch, error classification, and exponential backoff."""
from __future__ import annotations

import logging
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import NotFoundError
from app.core.security import canonical_json, sign_webhook_payload
from app.models.entities import (
    ApiClient,
    AuditEvent,
    DeliveryAttempt,
    VerificationRequest,
    WebhookDelivery,
)
from app.repositories.audit_repo import AuditEventRepository
from app.repositories.webhook_repo import WebhookDeliveryRepository

logger = logging.getLogger("verifyflow.webhooks")

REMEDIATION_HINTS: dict[str, str] = {
    "timeout": "Partner endpoint exceeded the HTTP timeout. Ensure your receiver acknowledges with 2xx within 5s and processes heavy work asynchronously.",
    "connection_error": "Could not reach the destination URL. Verify DNS, TLS certificate, firewall rules, and that the receiver service is running.",
    "http_4xx": "Partner endpoint returned a non-retryable 4xx status. Verify endpoint path, authentication, and HMAC-SHA256 signature verification logic.",
    "rate_limited": "Partner endpoint returned HTTP 429. Backoff retries are scheduled automatically.",
    "http_5xx": "Partner endpoint returned a 5xx server error. Exponential backoff retries are scheduled; inspect partner application logs.",
}


def compute_backoff_seconds(attempt_number: int, base_seconds: int) -> int:
    return base_seconds * (2 ** max(attempt_number - 1, 0))


def classify_http_status(status_code: int) -> tuple[str, bool]:
    """Return (classification, is_retryable)."""
    if 200 <= status_code < 300:
        return "none", False
    if status_code == 408:
        return "timeout", True
    if status_code == 429:
        return "rate_limited", True
    if 400 <= status_code < 500:
        return "http_4xx", False
    return "http_5xx", True


def build_webhook_event_payload(verification: VerificationRequest) -> dict[str, Any]:
    return {
        "event": "verification.completed",
        "simulated": True,
        "simulation_notice": verification.simulation_notice,
        "data": {
            "id": verification.id,
            "customer_reference": verification.customer_reference,
            "document_type": verification.document_type,
            "country_code": verification.country_code,
            "simulated_risk": verification.simulated_risk,
            "status": verification.status,
            "decision": verification.decision,
            "decision_reason": verification.decision_reason,
            "confidence_band": verification.confidence_band,
            "risk_signals": verification.risk_signals,
            "correlation_id": verification.correlation_id,
            "completed_at": (
                verification.completed_at.isoformat() if verification.completed_at else None
            ),
        },
    }


class WebhookService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.repo = WebhookDeliveryRepository(db)
        self.audit_repo = AuditEventRepository(db)
        self.settings = get_settings()

    def create_delivery(
        self, verification: VerificationRequest, client: ApiClient
    ) -> WebhookDelivery:
        payload = build_webhook_event_payload(verification)
        body = canonical_json(payload).encode("utf-8")
        ts, digest, header_value = sign_webhook_payload(client.webhook_signing_secret, body)

        delivery = WebhookDelivery(
            id=f"whd_{uuid.uuid4().hex[:12]}",
            verification_id=verification.id,
            destination_url=verification.webhook_url,
            event_type="verification.completed",
            payload=payload,
            signature=digest,
            signature_header=header_value,
            signature_timestamp=ts,
            status="pending",
            attempt_count=0,
            max_attempts=self.settings.webhook_max_attempts,
        )
        self.repo.create(delivery)
        self.audit_repo.add(
            AuditEvent(
                id=f"evt_{uuid.uuid4().hex[:12]}",
                entity_type="webhook_delivery",
                entity_id=delivery.id,
                event_type="webhook.queued",
                actor="system",
                correlation_id=verification.correlation_id,
                details={
                    "verification_id": verification.id,
                    "destination_url": delivery.destination_url,
                },
            )
        )
        self.db.commit()
        self.db.refresh(delivery)
        return delivery

    async def dispatch_delivery(
        self,
        delivery_id: str,
        *,
        actor: str = "worker",
        http_client: httpx.AsyncClient | None = None,
    ) -> WebhookDelivery:
        delivery = self.repo.get_by_id(delivery_id)
        if delivery is None:
            raise NotFoundError("WebhookDelivery", delivery_id)

        verification = self.db.get(VerificationRequest, delivery.verification_id)
        client = self.db.get(ApiClient, verification.client_id) if verification else None
        secret = client.webhook_signing_secret if client else self.settings.webhook_signing_secret
        correlation_id = verification.correlation_id if verification else "-"

        body_str = canonical_json(delivery.payload)
        body_bytes = body_str.encode("utf-8")
        ts, digest, header_value = sign_webhook_payload(secret, body_bytes)

        delivery.signature = digest
        delivery.signature_header = header_value
        delivery.signature_timestamp = ts
        delivery.attempt_count += 1
        attempt_number = delivery.attempt_count

        headers = {
            "Content-Type": "application/json",
            "User-Agent": "VerifyFlow-Webhook-Dispatcher/1.0",
            "X-VerifyFlow-Event": delivery.event_type,
            "X-VerifyFlow-Delivery-Id": delivery.id,
            "X-VerifyFlow-Attempt": str(attempt_number),
            "X-VerifyFlow-Timestamp": str(ts),
            "X-VerifyFlow-Signature": header_value,
            "X-VerifyFlow-Simulated": "true",
        }

        start = time.perf_counter()
        response_status: int | None = None
        response_body: str | None = None
        error_classification = "none"
        error_message: str | None = None
        retryable = False

        try:
            if http_client is not None:
                resp = await http_client.post(
                    delivery.destination_url,
                    content=body_bytes,
                    headers=headers,
                    timeout=self.settings.webhook_timeout_seconds,
                )
            else:
                async with httpx.AsyncClient(timeout=self.settings.webhook_timeout_seconds) as ac:
                    resp = await ac.post(delivery.destination_url, content=body_bytes, headers=headers)

            response_status = resp.status_code
            response_body = resp.text[:1000] if resp.text else ""
            error_classification, retryable = classify_http_status(resp.status_code)
            if error_classification != "none":
                error_message = f"Partner endpoint responded with HTTP {resp.status_code}."
        except httpx.TimeoutException as exc:
            error_classification = "timeout"
            error_message = f"Request timed out after {self.settings.webhook_timeout_seconds}s: {exc}"
            retryable = True
        except httpx.RequestError as exc:
            error_classification = "connection_error"
            error_message = f"Connection failed: {exc}"
            retryable = True

        latency_ms = max(int((time.perf_counter() - start) * 1000), 1)
        now = datetime.now(timezone.utc)

        attempt = DeliveryAttempt(
            id=f"att_{uuid.uuid4().hex[:12]}",
            delivery_id=delivery.id,
            attempt_number=attempt_number,
            request_headers=headers,
            response_status=response_status,
            response_body=response_body,
            latency_ms=latency_ms,
            error_classification=error_classification,
            error_message=error_message,
            attempted_at=now,
        )
        self.repo.add_attempt(attempt)

        delivery.last_http_status = response_status
        delivery.last_error_classification = error_classification
        delivery.last_error_message = error_message

        if error_classification == "none":
            delivery.status = "delivered"
            delivery.delivered_at = now
            delivery.next_retry_at = None
            delivery.remediation_hint = None
            audit_event_type = "webhook.delivered"
        elif retryable and attempt_number < delivery.max_attempts:
            delay_seconds = compute_backoff_seconds(
                attempt_number, self.settings.webhook_backoff_base_seconds
            )
            delivery.status = "retrying"
            delivery.next_retry_at = now + timedelta(seconds=delay_seconds)
            delivery.remediation_hint = REMEDIATION_HINTS.get(error_classification)
            audit_event_type = "webhook.retry_scheduled"
        else:
            delivery.status = "dead_letter"
            delivery.next_retry_at = None
            delivery.remediation_hint = REMEDIATION_HINTS.get(
                error_classification,
                "Delivery moved to dead-letter state. Inspect receiver logs and use Manual Retry after fixing the endpoint.",
            )
            audit_event_type = "webhook.dead_lettered"

        self.audit_repo.add(
            AuditEvent(
                id=f"evt_{uuid.uuid4().hex[:12]}",
                entity_type="webhook_delivery",
                entity_id=delivery.id,
                event_type=audit_event_type,
                actor=actor,
                correlation_id=correlation_id,
                details={
                    "attempt_number": attempt_number,
                    "status": delivery.status,
                    "http_status": response_status,
                    "error_classification": error_classification,
                    "latency_ms": latency_ms,
                    "next_retry_at": (
                        delivery.next_retry_at.isoformat() if delivery.next_retry_at else None
                    ),
                },
            )
        )
        self.db.commit()
        return self.repo.get_by_id(delivery.id) or delivery

    async def manual_retry(
        self,
        delivery_id: str,
        client_id: str,
        *,
        actor: str = "operator",
        http_client: httpx.AsyncClient | None = None,
    ) -> WebhookDelivery:
        delivery = self.repo.get_by_id_for_client(delivery_id, client_id)
        if delivery is None:
            raise NotFoundError("WebhookDelivery", delivery_id)

        verification = self.db.get(VerificationRequest, delivery.verification_id)
        correlation_id = verification.correlation_id if verification else "-"

        if delivery.attempt_count >= delivery.max_attempts:
            delivery.max_attempts = delivery.attempt_count + 1

        delivery.status = "pending"
        delivery.next_retry_at = None
        self.audit_repo.add(
            AuditEvent(
                id=f"evt_{uuid.uuid4().hex[:12]}",
                entity_type="webhook_delivery",
                entity_id=delivery.id,
                event_type="webhook.manual_retry_requested",
                actor=actor,
                correlation_id=correlation_id,
                details={"previous_attempts": delivery.attempt_count},
            )
        )
        self.db.commit()
        return await self.dispatch_delivery(delivery.id, actor=actor, http_client=http_client)
