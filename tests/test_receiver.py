"""Tests for the standalone demo webhook receiver service."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.core.security import sign_webhook_payload
from webhook_receiver.app import WEBHOOK_SECRET, create_receiver_app


def test_receiver_verifies_signature_and_simulates_flaky_mode():
    app = create_receiver_app()
    with TestClient(app) as client:
        body = json.dumps({"event": "verification.completed", "simulated": True}).encode("utf-8")
        _, _, sig_header = sign_webhook_payload(WEBHOOK_SECRET, body)

        ok = client.post(
            "/webhook",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-VerifyFlow-Signature": sig_header,
                "X-VerifyFlow-Event": "verification.completed",
            },
        )
        assert ok.status_code == 200
        assert ok.json()["signature_verified"] is True

        bad_sig = client.post(
            "/webhook",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-VerifyFlow-Signature": "t=100,v1=deadbeef",
            },
        )
        assert bad_sig.status_code == 401

        # Enable flaky mode: fail next 2 requests with 502, then 200
        mode_resp = client.post("/mode", json={"mode": "flaky", "fail_next_n": 2})
        assert mode_resp.status_code == 200

        r1 = client.post("/webhook", content=body, headers={"X-VerifyFlow-Signature": sig_header})
        r2 = client.post("/webhook", content=body, headers={"X-VerifyFlow-Signature": sig_header})
        r3 = client.post("/webhook", content=body, headers={"X-VerifyFlow-Signature": sig_header})
        assert r1.status_code == 502
        assert r2.status_code == 502
        assert r3.status_code == 200

        events = client.get("/events")
        assert events.status_code == 200
        assert len(events.json()) == 5
