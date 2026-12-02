"""API tests covering auth, idempotency, state transitions, validation, and metrics."""
from __future__ import annotations

import uuid

from app.core.security import hash_api_key
from app.models.entities import ApiClient

VALID_KEY = "demo_partner_key_change_me"


def _headers(idem_key: str = "demo-001", api_key: str = VALID_KEY) -> dict[str, str]:
    return {"X-API-Key": api_key, "Idempotency-Key": idem_key}


def _payload(risk: str = "low", ref: str = "SYNTH-CUST-1024") -> dict:
    return {
        "customer_reference": ref,
        "document_type": "passport",
        "country_code": "IN",
        "webhook_url": "https://example.org/webhooks/verifyflow",
        "simulated_risk": risk,
        "synthetic_metadata": {"channel": "pytest"},
    }


def test_health_and_readiness(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"

    ready = client.get("/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["status"] == "ready"
    assert body["database"] == "connected"


def test_rejects_missing_invalid_and_inactive_api_keys(client, db_session):
    missing = client.get("/v1/integration/metrics")
    assert missing.status_code == 401
    assert missing.json()["error"]["code"] == "MISSING_API_KEY"

    invalid = client.get("/v1/integration/metrics", headers={"X-API-Key": "wrong"})
    assert invalid.status_code == 401
    assert invalid.json()["error"]["code"] == "INVALID_API_KEY"

    inactive_key = "inactive_sandbox_key"
    db_session.add(
        ApiClient(
            id=f"cli_{uuid.uuid4().hex[:8]}",
            name="Inactive Partner",
            environment="sandbox",
            key_prefix="inactive",
            key_hash=hash_api_key(inactive_key),
            webhook_signing_secret="secret",
            is_active=False,
        )
    )
    db_session.commit()

    inactive_resp = client.get(
        "/v1/integration/metrics", headers={"X-API-Key": inactive_key}
    )
    assert inactive_resp.status_code == 401
    assert inactive_resp.json()["error"]["code"] == "INACTIVE_CLIENT"


def test_create_and_fetch_verification_with_simulated_paths(client):
    expected_decisions = {
        "low": "approved",
        "medium": "manual_review",
        "high": "rejected",
    }
    for idx, (risk, expected_decision) in enumerate(expected_decisions.items()):
        resp = client.post(
            "/v1/verifications",
            headers=_headers(f"path-{idx}"),
            json=_payload(risk=risk, ref=f"SYNTH-PATH-{idx}"),
        )
        assert resp.status_code == 202
        assert resp.headers.get("X-Idempotent-Replay") == "false"
        vid = resp.json()["id"]

        fetched = client.get(f"/v1/verifications/{vid}", headers={"X-API-Key": VALID_KEY})
        assert fetched.status_code == 200
        data = fetched.json()
        assert data["status"] == "completed"
        assert data["decision"] == expected_decision
        assert "SIMULATED DECISION" in data["simulation_notice"]
        assert len(data["risk_signals"]) >= 1

        events = client.get(
            f"/v1/verifications/{vid}/events", headers={"X-API-Key": VALID_KEY}
        )
        assert events.status_code == 200
        event_types = [e["event_type"] for e in events.json()]
        assert "verification.accepted" in event_types
        assert "verification.processing" in event_types
        assert "verification.completed" in event_types


def test_idempotency_replay_and_conflict(client):
    first = client.post(
        "/v1/verifications",
        headers=_headers("idem-replay-1"),
        json=_payload(risk="low", ref="SYNTH-IDEM-1"),
    )
    assert first.status_code == 202
    assert first.headers.get("X-Idempotent-Replay") == "false"

    replay = client.post(
        "/v1/verifications",
        headers=_headers("idem-replay-1"),
        json=_payload(risk="low", ref="SYNTH-IDEM-1"),
    )
    assert replay.status_code == 202
    assert replay.headers.get("X-Idempotent-Replay") == "true"
    assert replay.json()["id"] == first.json()["id"]

    conflict = client.post(
        "/v1/verifications",
        headers=_headers("idem-replay-1"),
        json=_payload(risk="high", ref="SYNTH-IDEM-1"),
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"


def test_synthetic_only_validation_guards(client):
    bad_ref = client.post(
        "/v1/verifications",
        headers=_headers("bad-ref-1"),
        json=_payload(ref="123456789012"),
    )
    assert bad_ref.status_code == 422
    assert bad_ref.json()["error"]["code"] == "REQUEST_VALIDATION_FAILED"

    bad_meta = client.post(
        "/v1/verifications",
        headers=_headers("bad-meta-1"),
        json={
            **_payload(ref="SYNTH-OK-1"),
            "synthetic_metadata": {"aadhaar": "999988887777"},
        },
    )
    assert bad_meta.status_code == 422


def test_not_found_and_filtering_and_metrics(client):
    missing = client.get("/v1/verifications/vrf_does_not_exist", headers={"X-API-Key": VALID_KEY})
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "RESOURCE_NOT_FOUND"

    client.post(
        "/v1/verifications",
        headers=_headers("filter-1"),
        json=_payload(risk="low", ref="SYNTH-ALPHA-1"),
    )
    client.post(
        "/v1/verifications",
        headers=_headers("filter-2"),
        json=_payload(risk="high", ref="SYNTH-BETA-2"),
    )

    listed = client.get(
        "/v1/verifications?search=ALPHA&decision=approved",
        headers={"X-API-Key": VALID_KEY},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["customer_reference"] == "SYNTH-ALPHA-1"

    metrics = client.get("/v1/integration/metrics", headers={"X-API-Key": VALID_KEY})
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["total_requests"] == 2
    assert m["decisions"]["approved"] == 1
    assert m["decisions"]["rejected"] == 1

    clients_resp = client.get("/v1/clients", headers={"X-API-Key": VALID_KEY})
    assert clients_resp.status_code == 200
    assert len(clients_resp.json()) >= 1
    assert "key_hash" not in clients_resp.json()[0]
    assert "webhook_signing_secret" not in clients_resp.json()[0]
