"""Pydantic schemas for webhook deliveries, attempts, and signature verification."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DeliveryAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    delivery_id: str
    attempt_number: int
    request_headers: dict[str, Any]
    response_status: int | None = None
    response_body: str | None = None
    latency_ms: int
    error_classification: str
    error_message: str | None = None
    attempted_at: datetime


class WebhookDeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    verification_id: str
    destination_url: str
    event_type: str
    payload: dict[str, Any]
    signature: str
    signature_header: str
    signature_timestamp: int
    status: str
    attempt_count: int
    max_attempts: int
    next_retry_at: datetime | None = None
    last_http_status: int | None = None
    last_error_classification: str | None = None
    last_error_message: str | None = None
    remediation_hint: str | None = None
    delivered_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    attempts: list[DeliveryAttemptResponse] = Field(default_factory=list)


class WebhookDeliveryListResponse(BaseModel):
    items: list[WebhookDeliveryResponse]
    total: int
    limit: int
    offset: int


class ManualRetryResponse(BaseModel):
    delivery: WebhookDeliveryResponse
    message: str


class VerifySignatureRequest(BaseModel):
    payload: dict[str, Any]
    signature_header: str = Field(examples=["t=1733110000,v1=abcdef..."])
    secret: str | None = Field(
        default=None,
        description="Optional override secret; defaults to the authenticated client's sandbox signing secret.",
    )
    tolerance_seconds: int = Field(default=300, ge=1, le=86400)


class VerifySignatureResponse(BaseModel):
    valid: bool
    reason: str
    timestamp: int | None = None
