"""API key hashing and HMAC-SHA256 webhook signature helpers."""
from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from typing import Any


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def verify_api_key_hash(provided_key: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(provided_key), stored_hash)


def canonical_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def compute_request_hash(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def sign_webhook_payload(
    secret: str,
    body: bytes,
    timestamp: int | None = None,
) -> tuple[int, str, str]:
    """Return (timestamp, raw_hex_hmac, formatted_header_value 't=...,v1=...')."""
    ts = timestamp if timestamp is not None else int(datetime.now(timezone.utc).timestamp())
    signed_content = f"{ts}.".encode("utf-8") + body
    digest = hmac.new(secret.encode("utf-8"), signed_content, hashlib.sha256).hexdigest()
    header_value = f"t={ts},v1={digest}"
    return ts, digest, header_value


def parse_signature_header(header_value: str) -> tuple[int | None, str | None]:
    parts: dict[str, str] = {}
    for segment in header_value.split(","):
        if "=" in segment:
            k, v = segment.strip().split("=", 1)
            parts[k.strip()] = v.strip()
    ts_raw = parts.get("t")
    v1 = parts.get("v1")
    if not ts_raw or not v1:
        return None, None
    try:
        return int(ts_raw), v1
    except ValueError:
        return None, None


def verify_webhook_signature(
    secret: str,
    body: bytes,
    signature_header: str,
    tolerance_seconds: int = 300,
    now_ts: int | None = None,
) -> tuple[bool, str]:
    """Verify HMAC-SHA256 signature and timestamp freshness."""
    ts, provided_v1 = parse_signature_header(signature_header)
    if ts is None or not provided_v1:
        return False, "Malformed X-VerifyFlow-Signature header; expected 't=<unix_ts>,v1=<hex>'."

    current_ts = now_ts if now_ts is not None else int(datetime.now(timezone.utc).timestamp())
    if abs(current_ts - ts) > tolerance_seconds:
        return False, f"Signature timestamp outside tolerance window ({tolerance_seconds}s)."

    _, expected_v1, _ = sign_webhook_payload(secret=secret, body=body, timestamp=ts)
    if not hmac.compare_digest(provided_v1, expected_v1):
        return False, "HMAC-SHA256 signature digest mismatch."

    return True, "Signature and timestamp verified."
