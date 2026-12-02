"""Tests for HMAC-SHA256 signing, error classification, exponential backoff, dead-letter, and manual retry."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from app.core.security import canonical_json, sign_webhook_payload, verify_webhook_signature
from app.models.entities import ApiClient, VerificationRequest
from app.services.webhook_service import (
    WebhookService,
    classify_http_status,
    compute_backoff_seconds,
)
from app.workers.retry_scheduler import run_due_retries_once


def _seed_verification(db_session) -> tuple[ApiClient, VerificationRequest]:
    client = db_session.get(ApiClient, "cli_demo_fintech")
    assert client is not None
    vrf = VerificationRequest(
        id=f"vrf_{uuid.uuid4().hex[:10]}",
        client_id=client.id,
        idempotency_key=f"idem-{uuid.uuid4().hex[:8]}",
        request_hash="hash123",
        customer_reference="SYNTH-WH-100",
        document_type="passport",
        country_code="IN",
        webhook_url="https://partner.example/webhook",
        simulated_risk="low",
        synthetic_metadata={},
        status="completed",
        decision="approved",
        decision_reason="Simulated approval",
        confidence_band="simulated_high",
        risk_signals=[],
        correlation_id="corr_test_wh",
        completed_at=datetime.now(timezone.utc),
    )
    db_session.add(vrf)
    db_session.commit()
    return client, vrf


def test_hmac_signing_and_verification_roundtrip(client):
    secret = "demo_webhook_secret_change_me"
    payload = {"event": "verification.completed", "data": {"id": "vrf_123"}}
    raw = canonical_json(payload).encode("utf-8")
    now_ts = int(datetime.now(timezone.utc).timestamp())

    ts, digest, header = sign_webhook_payload(secret, raw, timestamp=now_ts)
    assert header == f"t={ts},v1={digest}"

    ok, _ = verify_webhook_signature(secret, raw, header, now_ts=now_ts)
    assert ok is True

    tampered_ok, msg = verify_webhook_signature(secret, b'{"tampered":true}', header, now_ts=now_ts)
    assert tampered_ok is False
    assert "mismatch" in msg.lower()

    expired_ok, exp_msg = verify_webhook_signature(
        secret, raw, header, tolerance_seconds=60, now_ts=now_ts + 120
    )
    assert expired_ok is False
    assert "tolerance" in exp_msg.lower()

    resp = client.post(
        "/v1/webhooks/verify-signature",
        headers={"X-API-Key": "demo_partner_key_change_me"},
        json={"payload": payload, "signature_header": header},
    )
    assert resp.status_code == 200
    assert resp.json()["valid"] is True


def test_backoff_and_status_classification():
    assert compute_backoff_seconds(1, 5) == 5
    assert compute_backoff_seconds(2, 5) == 10
    assert compute_backoff_seconds(3, 5) == 20
    assert classify_http_status(200) == ("none", False)
    assert classify_http_status(400) == ("http_4xx", False)
    assert classify_http_status(429) == ("rate_limited", True)
    assert classify_http_status(503) == ("http_5xx", True)


@pytest.mark.asyncio
async def test_webhook_exponential_backoff_dead_letter_and_manual_retry(db_session):
    api_client, vrf = _seed_verification(db_session)
    service = WebhookService(db_session)
    delivery = service.create_delivery(vrf, api_client)
    assert delivery.status == "pending"

    def fail_503(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, text="Upstream busy")

    async with httpx.AsyncClient(transport=httpx.MockTransport(fail_503)) as mock_http:
        # Attempt 1 -> retrying (backoff 5s)
        d1 = await service.dispatch_delivery(delivery.id, http_client=mock_http)
        assert d1.status == "retrying"
        assert d1.attempt_count == 1
        assert d1.last_error_classification == "http_5xx"
        assert d1.next_retry_at is not None

        # Simulate time elapsed for Attempt 2
        d1.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db_session.commit()
        processed = await run_due_retries_once(db_session, http_client=mock_http)
        assert processed == 1

        d2 = service.repo.get_by_id(delivery.id)
        assert d2 is not None
        assert d2.status == "retrying"
        assert d2.attempt_count == 2

        # Attempt 3 -> max_attempts=3 exhausted -> dead_letter
        d2.next_retry_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db_session.commit()
        await run_due_retries_once(db_session, http_client=mock_http)

        d3 = service.repo.get_by_id(delivery.id)
        assert d3 is not None
        assert d3.status == "dead_letter"
        assert d3.attempt_count == 3
        assert d3.next_retry_at is None
        assert d3.remediation_hint is not None

    # Partner recovers -> manual retry succeeds and verifies signed headers
    captured_headers: dict[str, str] = {}

    def succeed_200(request: httpx.Request) -> httpx.Response:
        captured_headers.update(dict(request.headers))
        return httpx.Response(200, json={"received": True})

    async with httpx.AsyncClient(transport=httpx.MockTransport(succeed_200)) as ok_http:
        recovered = await service.manual_retry(
            delivery.id, api_client.id, actor="operator:test", http_client=ok_http
        )
        assert recovered.status == "delivered"
        assert recovered.attempt_count == 4
        assert recovered.delivered_at is not None
        assert "x-verifyflow-signature" in captured_headers
        assert captured_headers.get("x-verifyflow-simulated") == "true"


@pytest.mark.asyncio
async def test_webhook_timeout_and_non_retryable_4xx(db_session):
    api_client, vrf = _seed_verification(db_session)
    service = WebhookService(db_session)
    d_timeout = service.create_delivery(vrf, api_client)

    def raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Timed out", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(raise_timeout)) as timeout_http:
        res = await service.dispatch_delivery(d_timeout.id, http_client=timeout_http)
        assert res.status == "retrying"
        assert res.last_error_classification == "timeout"

    d_4xx = service.create_delivery(vrf, api_client)

    def return_400(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, text=json.dumps({"error": "bad signature"}))

    async with httpx.AsyncClient(transport=httpx.MockTransport(return_400)) as bad_http:
        res400 = await service.dispatch_delivery(d_4xx.id, http_client=bad_http)
        assert res400.status == "dead_letter"
        assert res400.last_error_classification == "http_4xx"
        assert res400.remediation_hint is not None
