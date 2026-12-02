"""Pydantic schemas for integration metrics, onboarding progress, and API clients."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class DecisionDistribution(BaseModel):
    approved: int
    manual_review: int
    rejected: int


class WebhookStatusDistribution(BaseModel):
    delivered: int
    retrying: int
    dead_letter: int
    pending: int


class OnboardingStep(BaseModel):
    key: str
    title: str
    description: str
    completed: bool


class IncidentSummary(BaseModel):
    delivery_id: str
    verification_id: str
    destination_url: str
    status: str
    error_classification: str | None = None
    error_message: str | None = None
    remediation_hint: str | None = None
    attempt_count: int
    updated_at: datetime


class IntegrationMetricsResponse(BaseModel):
    simulation_banner: str
    total_requests: int
    completed_requests: int
    processing_requests: int
    completion_rate_pct: float
    decisions: DecisionDistribution
    webhook_deliveries: int
    webhook_success_rate_pct: float
    avg_webhook_latency_ms: float
    webhook_statuses: WebhookStatusDistribution
    onboarding_progress_pct: int
    onboarding_steps: list[OnboardingStep]
    recent_incidents: list[IncidentSummary]
    integration_health: Literal["healthy", "degraded", "action_required"]


class ApiClientResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    environment: str
    key_prefix: str
    default_webhook_url: str | None = None
    is_active: bool
    created_at: datetime
