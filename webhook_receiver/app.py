"""Standalone local webhook receiver for end-to-end VerifyFlow integration demos."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import FastAPI, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

WEBHOOK_SECRET = os.getenv("WEBHOOK_SIGNING_SECRET", "demo_webhook_secret_change_me")
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

ReceiverMode = Literal["healthy", "server_error", "bad_request", "slow_timeout", "flaky"]


class ModeConfig(BaseModel):
    mode: ReceiverMode = "healthy"
    fail_next_n: int = Field(default=2, ge=0, le=10)
    delay_seconds: float = Field(default=6.5, ge=0.1, le=30.0)


def verify_signature(secret: str, raw_body: bytes, header_value: str | None) -> tuple[bool, str]:
    if not header_value:
        return False, "Missing X-VerifyFlow-Signature header."
    parts: dict[str, str] = {}
    for seg in header_value.split(","):
        if "=" in seg:
            k, v = seg.strip().split("=", 1)
            parts[k.strip()] = v.strip()
    ts_str = parts.get("t")
    provided = parts.get("v1")
    if not ts_str or not provided:
        return False, "Malformed signature header."
    try:
        ts = int(ts_str)
    except ValueError:
        return False, "Invalid signature timestamp."
    if abs(int(time.time()) - ts) > 300:
        return False, "Timestamp outside 300s replay window."

    signed_content = f"{ts}.".encode("utf-8") + raw_body
    expected = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided, expected):
        return False, "HMAC-SHA256 digest mismatch."
    return True, "HMAC-SHA256 signature & timestamp verified."


def create_receiver_app() -> FastAPI:
    app = FastAPI(
        title="VerifyFlow Demo Webhook Receiver",
        version="1.0.0",
        description="Local partner webhook simulator supporting signature verification and failure modes.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=CORS_ORIGINS or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    state: dict[str, Any] = {
        "mode": "healthy",
        "remaining_failures": 0,
        "delay_seconds": 6.5,
        "events": deque(maxlen=50),
    }

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "healthy",
            "service": "verifyflow-demo-receiver",
            "mode": state["mode"],
        }

    @app.get("/mode")
    def get_mode() -> dict[str, Any]:
        return {
            "mode": state["mode"],
            "remaining_failures": state["remaining_failures"],
            "delay_seconds": state["delay_seconds"],
            "received_count": len(state["events"]),
        }

    @app.post("/mode")
    def set_mode(cfg: ModeConfig) -> dict[str, Any]:
        state["mode"] = cfg.mode
        state["remaining_failures"] = cfg.fail_next_n if cfg.mode == "flaky" else 0
        state["delay_seconds"] = cfg.delay_seconds
        return get_mode()

    @app.get("/events")
    def list_events() -> list[dict[str, Any]]:
        return list(state["events"])

    @app.delete("/events")
    def clear_events() -> dict[str, str]:
        state["events"].clear()
        return {"status": "cleared"}

    @app.post("/webhook")
    async def receive_webhook(
        request: Request,
        x_verifyflow_signature: str | None = Header(default=None),
        x_verifyflow_event: str | None = Header(default=None),
        x_verifyflow_delivery_id: str | None = Header(default=None),
        x_verifyflow_attempt: str | None = Header(default=None),
    ) -> JSONResponse:
        raw_body = await request.body()
        sig_valid, sig_reason = verify_signature(
            WEBHOOK_SECRET, raw_body, x_verifyflow_signature
        )
        try:
            parsed_payload = json.loads(raw_body.decode("utf-8"))
        except Exception:
            parsed_payload = {"raw": raw_body.decode("utf-8", errors="replace")}

        mode = state["mode"]
        status_code = 200
        outcome = "accepted"

        if mode == "server_error":
            status_code = 503
            outcome = "simulated_503_unavailable"
        elif mode == "bad_request":
            status_code = 400
            outcome = "simulated_400_bad_request"
        elif mode == "slow_timeout":
            await asyncio.sleep(state["delay_seconds"])
            status_code = 200
            outcome = "delayed_200_ok"
        elif mode == "flaky" and state["remaining_failures"] > 0:
            state["remaining_failures"] -= 1
            status_code = 502
            outcome = f"simulated_flaky_502 (remaining_failures={state['remaining_failures']})"
        elif not sig_valid:
            status_code = 401
            outcome = "invalid_signature"

        event_record = {
            "id": f"rcv_{uuid.uuid4().hex[:10]}",
            "received_at": datetime.now(timezone.utc).isoformat(),
            "mode": mode,
            "response_status": status_code,
            "outcome": outcome,
            "signature_verified": sig_valid,
            "signature_reason": sig_reason,
            "headers": {
                "x-verifyflow-event": x_verifyflow_event,
                "x-verifyflow-delivery-id": x_verifyflow_delivery_id,
                "x-verifyflow-attempt": x_verifyflow_attempt,
                "x-verifyflow-signature": x_verifyflow_signature,
            },
            "payload": parsed_payload,
        }
        state["events"].appendleft(event_record)

        return JSONResponse(
            status_code=status_code,
            content={
                "received": status_code == 200,
                "outcome": outcome,
                "signature_verified": sig_valid,
                "signature_reason": sig_reason,
            },
        )

    return app


app = create_receiver_app()
