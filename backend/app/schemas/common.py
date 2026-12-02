"""Common API schemas for health, readiness, pagination, and standardized errors."""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str = Field(examples=["IDEMPOTENCY_CONFLICT"])
    message: str
    details: Any = None
    remediation: str | None = None
    correlation_id: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class HealthResponse(BaseModel):
    status: str = Field(examples=["healthy"])
    service: str = Field(examples=["verifyflow-api"])
    environment: str
    version: str


class ReadinessResponse(BaseModel):
    status: str = Field(examples=["ready"])
    database: str = Field(examples=["connected"])
    worker: str = Field(examples=["active"])


class PaginationMeta(BaseModel):
    total: int
    limit: int
    offset: int
