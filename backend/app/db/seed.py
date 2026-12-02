"""Synthetic demo data seeder for VerifyFlow Integration Studio."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import canonical_json, compute_request_hash, hash_api_key, sign_webhook_payload
from app.models.entities import (
    ApiClient,
    AuditEvent,
    DeliveryAttempt,
    VerificationRequest,
    WebhookDelivery,
)
from app.services.decision_engine import evaluate_simulated_risk
from app.services.webhook_service import REMEDIATION_HINTS, build_webhook_event_payload


def ensure_default_client(db: Session) -> ApiClient:
    settings = get_settings()
    key_hash = hash_api_key(settings.partner_api_key)
    client = db.scalar(select(ApiClient).where(ApiClient.key_hash == key_hash))
    if client is not None:
        return client

    client = ApiClient(
        id="cli_demo_fintech",
        name="FinNova Lending Sandbox",
        environment="sandbox",
        key_prefix=settings.partner_api_key[:10],
        key_hash=key_hash,
        webhook_signing_secret=settings.webhook_signing_secret,
        default_webhook_url=f"{settings.webhook_receiver_url.rstrip('/')}/webhook",
        is_active=True,
    )
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


def seed_demo_records(db: Session) -> None:
    """Populate realistic synthetic verification and webhook records if database is empty."""
    settings = get_settings()
    client = ensure_default_client(db)
    if not settings.seed_demo_data:
        return

    existing_count = int(db.scalar(select(func.count()).select_from(VerificationRequest)) or 0)
    if existing_count > 0:
        return

    now = datetime.now(timezone.utc)
    receiver_url = f"{settings.webhook_receiver_url.rstrip('/')}/webhook"

    samples = [
        {
            "id": "vrf_demo_1001",
            "idempotency_key": "seed-idem-1001",
            "customer_reference": "SYNTH-LOAN-4801",
            "document_type": "passport",
            "country_code": "IN",
            "simulated_risk": "low",
            "delivery_outcome": "delivered",
            "minutes_ago": 52,
            "latency_ms": 84,
        },
        {
            "id": "vrf_demo_1002",
            "idempotency_key": "seed-idem-1002",
            "customer_reference": "SYNTH-LOAN-4802",
            "document_type": "drivers_license",
            "country_code": "US",
            "simulated_risk": "medium",
            "delivery_outcome": "delivered",
            "minutes_ago": 44,
            "latency_ms": 112,
        },
        {
            "id": "vrf_demo_1003",
            "idempotency_key": "seed-idem-1003",
            "customer_reference": "SYNTH-LOAN-4803",
            "document_type": "national_id",
            "country_code": "SG",
            "simulated_risk": "high",
            "delivery_outcome": "dead_letter",
            "minutes_ago": 35,
            "latency_ms": 5002,
        },
        {
            "id": "vrf_demo_1004",
            "idempotency_key": "seed-idem-1004",
            "customer_reference": "SYNTH-LOAN-4804",
            "document_type": "passport",
            "country_code": "GB",
            "simulated_risk": "low",
            "delivery_outcome": "delivered",
            "minutes_ago": 27,
            "latency_ms": 67,
        },
        {
            "id": "vrf_demo_1005",
            "idempotency_key": "seed-idem-1005",
            "customer_reference": "SYNTH-LOAN-4805",
            "document_type": "national_id",
            "country_code": "IN",
            "simulated_risk": "medium",
            "delivery_outcome": "retrying",
            "minutes_ago": 14,
            "latency_ms": 245,
        },
        {
            "id": "vrf_demo_1006",
            "idempotency_key": "seed-idem-1006",
            "customer_reference": "SYNTH-LOAN-4806",
            "document_type": "drivers_license",
            "country_code": "AE",
            "simulated_risk": "low",
            "delivery_outcome": "delivered_after_retry",
            "minutes_ago": 8,
            "latency_ms": 95,
        },
    ]

    for idx, sample in enumerate(samples):
        created_at = now - timedelta(minutes=sample["minutes_ago"])
        completed_at = created_at + timedelta(seconds=2)
        outcome = evaluate_simulated_risk(sample["simulated_risk"])
        req_payload = {
            "customer_reference": sample["customer_reference"],
            "document_type": sample["document_type"],
            "country_code": sample["country_code"],
            "webhook_url": receiver_url,
            "simulated_risk": sample["simulated_risk"],
            "synthetic_metadata": {"channel": "sandbox_seed", "cohort": "demo_v1"},
        }
        corr_id = f"corr_seed_{idx + 101}"
        verification = VerificationRequest(
            id=sample["id"],
            client_id=client.id,
            idempotency_key=sample["idempotency_key"],
            request_hash=compute_request_hash(req_payload),
            customer_reference=sample["customer_reference"],
            document_type=sample["document_type"],
            country_code=sample["country_code"],
            webhook_url=receiver_url,
            simulated_risk=sample["simulated_risk"],
            synthetic_metadata={"channel": "sandbox_seed", "cohort": "demo_v1"},
            status="completed",
            decision=outcome.decision,
            confidence_band=outcome.confidence_band,
            decision_reason=outcome.reason,
            risk_signals=outcome.risk_signals,
            simulation_notice=outcome.simulation_notice,
            correlation_id=corr_id,
            created_at=created_at,
            updated_at=completed_at,
            completed_at=completed_at,
        )
        db.add(verification)
        db.flush()

        db.add_all(
            [
                AuditEvent(
                    id=f"evt_{uuid.uuid4().hex[:12]}",
                    entity_type="verification",
                    entity_id=verification.id,
                    event_type="verification.accepted",
                    actor=client.id,
                    correlation_id=corr_id,
                    details={"customer_reference": verification.customer_reference},
                    created_at=created_at,
                ),
                AuditEvent(
                    id=f"evt_{uuid.uuid4().hex[:12]}",
                    entity_type="verification",
                    entity_id=verification.id,
                    event_type="verification.completed",
                    actor="decision_simulator",
                    correlation_id=corr_id,
                    details={"decision": outcome.decision, "simulated": True},
                    created_at=completed_at,
                ),
            ]
        )

        payload = build_webhook_event_payload(verification)
        body = canonical_json(payload).encode("utf-8")
        ts, digest, header_value = sign_webhook_payload(
            client.webhook_signing_secret, body, timestamp=int(completed_at.timestamp())
        )
        delivery_id = f"whd_demo_{idx + 101}"
        delivery_outcome = sample["delivery_outcome"]

        if delivery_outcome == "delivered":
            delivery = WebhookDelivery(
                id=delivery_id,
                verification_id=verification.id,
                destination_url=receiver_url,
                event_type="verification.completed",
                payload=payload,
                signature=digest,
                signature_header=header_value,
                signature_timestamp=ts,
                status="delivered",
                attempt_count=1,
                max_attempts=3,
                last_http_status=200,
                last_error_classification="none",
                delivered_at=completed_at + timedelta(seconds=1),
                created_at=completed_at,
                updated_at=completed_at + timedelta(seconds=1),
            )
            db.add(delivery)
            db.add(
                DeliveryAttempt(
                    id=f"att_{uuid.uuid4().hex[:12]}",
                    delivery_id=delivery_id,
                    attempt_number=1,
                    request_headers={
                        "X-VerifyFlow-Event": "verification.completed",
                        "X-VerifyFlow-Signature": header_value,
                        "X-VerifyFlow-Timestamp": str(ts),
                    },
                    response_status=200,
                    response_body='{"received":true,"signature_verified":true}',
                    latency_ms=sample["latency_ms"],
                    error_classification="none",
                    attempted_at=completed_at + timedelta(seconds=1),
                )
            )
        elif delivery_outcome == "delivered_after_retry":
            delivery = WebhookDelivery(
                id=delivery_id,
                verification_id=verification.id,
                destination_url=receiver_url,
                event_type="verification.completed",
                payload=payload,
                signature=digest,
                signature_header=header_value,
                signature_timestamp=ts,
                status="delivered",
                attempt_count=2,
                max_attempts=3,
                last_http_status=200,
                last_error_classification="none",
                delivered_at=completed_at + timedelta(seconds=8),
                created_at=completed_at,
                updated_at=completed_at + timedelta(seconds=8),
            )
            db.add(delivery)
            db.add_all(
                [
                    DeliveryAttempt(
                        id=f"att_{uuid.uuid4().hex[:12]}",
                        delivery_id=delivery_id,
                        attempt_number=1,
                        request_headers={
                            "X-VerifyFlow-Event": "verification.completed",
                            "X-VerifyFlow-Signature": header_value,
                        },
                        response_status=503,
                        response_body='{"error":"temporary upstream maintenance"}',
                        latency_ms=190,
                        error_classification="http_5xx",
                        error_message="Partner endpoint responded with HTTP 503.",
                        attempted_at=completed_at + timedelta(seconds=1),
                    ),
                    DeliveryAttempt(
                        id=f"att_{uuid.uuid4().hex[:12]}",
                        delivery_id=delivery_id,
                        attempt_number=2,
                        request_headers={
                            "X-VerifyFlow-Event": "verification.completed",
                            "X-VerifyFlow-Signature": header_value,
                        },
                        response_status=200,
                        response_body='{"received":true,"signature_verified":true}',
                        latency_ms=sample["latency_ms"],
                        error_classification="none",
                        attempted_at=completed_at + timedelta(seconds=8),
                    ),
                ]
            )
        elif delivery_outcome == "retrying":
            delivery = WebhookDelivery(
                id=delivery_id,
                verification_id=verification.id,
                destination_url=receiver_url,
                event_type="verification.completed",
                payload=payload,
                signature=digest,
                signature_header=header_value,
                signature_timestamp=ts,
                status="retrying",
                attempt_count=1,
                max_attempts=3,
                next_retry_at=now + timedelta(minutes=5),
                last_http_status=502,
                last_error_classification="http_5xx",
                last_error_message="Partner endpoint responded with HTTP 502.",
                remediation_hint=REMEDIATION_HINTS["http_5xx"],
                created_at=completed_at,
                updated_at=completed_at + timedelta(seconds=1),
            )
            db.add(delivery)
            db.add(
                DeliveryAttempt(
                    id=f"att_{uuid.uuid4().hex[:12]}",
                    delivery_id=delivery_id,
                    attempt_number=1,
                    request_headers={"X-VerifyFlow-Signature": header_value},
                    response_status=502,
                    response_body="Bad Gateway",
                    latency_ms=sample["latency_ms"],
                    error_classification="http_5xx",
                    error_message="Partner endpoint responded with HTTP 502.",
                    attempted_at=completed_at + timedelta(seconds=1),
                )
            )
        elif delivery_outcome == "dead_letter":
            delivery = WebhookDelivery(
                id=delivery_id,
                verification_id=verification.id,
                destination_url=receiver_url,
                event_type="verification.completed",
                payload=payload,
                signature=digest,
                signature_header=header_value,
                signature_timestamp=ts,
                status="dead_letter",
                attempt_count=3,
                max_attempts=3,
                last_http_status=None,
                last_error_classification="timeout",
                last_error_message="Request timed out after 5.0s while waiting for partner receiver.",
                remediation_hint=REMEDIATION_HINTS["timeout"],
                created_at=completed_at,
                updated_at=completed_at + timedelta(seconds=30),
            )
            db.add(delivery)
            for attempt_no in (1, 2, 3):
                db.add(
                    DeliveryAttempt(
                        id=f"att_{uuid.uuid4().hex[:12]}",
                        delivery_id=delivery_id,
                        attempt_number=attempt_no,
                        request_headers={"X-VerifyFlow-Signature": header_value},
                        response_status=None,
                        response_body=None,
                        latency_ms=5002,
                        error_classification="timeout",
                        error_message="Request timed out after 5.0s.",
                        attempted_at=completed_at + timedelta(seconds=attempt_no * 10),
                    )
                )

    db.commit()
