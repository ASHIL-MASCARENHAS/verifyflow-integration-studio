"""Pydantic schemas for synthetic verification requests and timelines."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator

FORBIDDEN_METADATA_KEYS = {
    "aadhaar",
    "aadhaar_number",
    "pan",
    "pan_number",
    "ssn",
    "social_security",
    "passport_number",
    "national_id_number",
    "biometric",
    "face_template",
    "dob",
    "date_of_birth",
    "password",
    "secret",
}

AADHAAR_LIKE_RE = re.compile(r"^\d{12}$")
PAN_LIKE_RE = re.compile(r"^[A-Z]{5}\d{4}[A-Z]$")


class RiskSignal(BaseModel):
    code: str
    severity: Literal["info", "warning", "critical"]
    label: str


class VerificationCreate(BaseModel):
    customer_reference: str = Field(
        min_length=3,
        max_length=80,
        description="Synthetic customer correlation reference (never real PII, Aadhaar, PAN, or government ID numbers).",
        examples=["SYNTH-CUST-1024"],
    )
    document_type: Literal["passport", "drivers_license", "national_id"] = Field(
        description="Synthetic document category for rules simulation.",
        examples=["passport"],
    )
    country_code: str = Field(
        min_length=2,
        max_length=2,
        description="ISO 3166-1 alpha-2 country code (uppercase).",
        examples=["IN"],
    )
    webhook_url: AnyHttpUrl = Field(
        description="Partner webhook endpoint receiving the signed completion event.",
        examples=["http://localhost:8001/webhook"],
    )
    simulated_risk: Literal["low", "medium", "high"] = Field(
        default="low",
        description="Deterministic risk path selector for the sandbox decision simulator.",
    )
    synthetic_metadata: dict[str, str] = Field(
        default_factory=dict,
        description="Optional non-PII synthetic tags (e.g., flow_version, channel).",
        examples=[{"channel": "web_sdk_demo", "tier": "standard"}],
    )

    @field_validator("country_code")
    @classmethod
    def validate_country_code(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized.isalpha() or len(normalized) != 2:
            raise ValueError("country_code must be a 2-letter ISO alpha-2 code (e.g. 'IN', 'US').")
        return normalized

    @field_validator("customer_reference")
    @classmethod
    def reject_real_id_patterns(cls, value: str) -> str:
        cleaned = value.strip()
        if AADHAAR_LIKE_RE.match(cleaned) or PAN_LIKE_RE.match(cleaned.upper()):
            raise ValueError(
                "customer_reference appears to match a real ID pattern; use synthetic references like 'SYNTH-CUST-1024'."
            )
        if "@" in cleaned:
            raise ValueError("customer_reference must not be an email address; use a synthetic identifier.")
        return cleaned

    @field_validator("synthetic_metadata")
    @classmethod
    def reject_pii_metadata_keys(cls, value: dict[str, str]) -> dict[str, str]:
        if len(value) > 10:
            raise ValueError("synthetic_metadata may contain at most 10 entries.")
        for key in value:
            if key.strip().lower() in FORBIDDEN_METADATA_KEYS:
                raise ValueError(
                    f"Metadata key '{key}' is blocked by the synthetic-only data policy."
                )
        return value


class VerificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    client_id: str
    idempotency_key: str
    customer_reference: str
    document_type: str
    country_code: str
    webhook_url: str
    simulated_risk: str
    synthetic_metadata: dict[str, Any]
    status: str
    decision: str | None = None
    decision_reason: str | None = None
    confidence_band: str | None = None
    risk_signals: list[RiskSignal] = Field(default_factory=list)
    simulation_notice: str
    correlation_id: str
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class VerificationListResponse(BaseModel):
    items: list[VerificationResponse]
    total: int
    limit: int
    offset: int


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    entity_type: str
    entity_id: str
    event_type: str
    actor: str
    correlation_id: str
    details: dict[str, Any]
    created_at: datetime
