"""Integration metrics, onboarding progress, and incident aggregation service."""
from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import (
    AuditEvent,
    DeliveryAttempt,
    VerificationRequest,
    WebhookDelivery,
)
from app.schemas.integration import (
    DecisionDistribution,
    IncidentSummary,
    IntegrationMetricsResponse,
    OnboardingStep,
    WebhookStatusDistribution,
)


class MetricsService:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_metrics(self, client_id: str) -> IntegrationMetricsResponse:
        verifications = list(
            self.db.scalars(
                select(VerificationRequest).where(VerificationRequest.client_id == client_id)
            ).all()
        )
        deliveries = list(
            self.db.scalars(
                select(WebhookDelivery)
                .join(VerificationRequest, WebhookDelivery.verification_id == VerificationRequest.id)
                .where(VerificationRequest.client_id == client_id)
                .order_by(WebhookDelivery.updated_at.desc())
            ).all()
        )

        total_requests = len(verifications)
        completed = [v for v in verifications if v.status == "completed"]
        processing_requests = sum(1 for v in verifications if v.status in ("accepted", "processing"))
        completion_rate = round((len(completed) / total_requests) * 100, 1) if total_requests else 0.0

        decisions = DecisionDistribution(
            approved=sum(1 for v in completed if v.decision == "approved"),
            manual_review=sum(1 for v in completed if v.decision == "manual_review"),
            rejected=sum(1 for v in completed if v.decision == "rejected"),
        )

        delivered_count = sum(1 for d in deliveries if d.status == "delivered")
        retrying_count = sum(1 for d in deliveries if d.status == "retrying")
        dead_letter_count = sum(1 for d in deliveries if d.status == "dead_letter")
        pending_count = sum(1 for d in deliveries if d.status == "pending")
        total_deliveries = len(deliveries)
        webhook_success_rate = (
            round((delivered_count / total_deliveries) * 100, 1) if total_deliveries else 0.0
        )

        avg_latency = self.db.scalar(
            select(func.avg(DeliveryAttempt.latency_ms))
            .join(WebhookDelivery, DeliveryAttempt.delivery_id == WebhookDelivery.id)
            .join(VerificationRequest, WebhookDelivery.verification_id == VerificationRequest.id)
            .where(VerificationRequest.client_id == client_id)
        )
        avg_latency_ms = round(float(avg_latency or 0.0), 1)

        manual_retry_count = int(
            self.db.scalar(
                select(func.count())
                .select_from(AuditEvent)
                .where(AuditEvent.event_type == "webhook.manual_retry_requested")
            )
            or 0
        )

        onboarding_steps = [
            OnboardingStep(
                key="sandbox_auth",
                title="Authenticate Sandbox Client",
                description="API key provisioned and verified via X-API-Key header.",
                completed=True,
            ),
            OnboardingStep(
                key="first_verification",
                title="Submit Idempotent Request",
                description="At least one verification created with an Idempotency-Key.",
                completed=total_requests > 0,
            ),
            OnboardingStep(
                key="async_decision",
                title="Observe Simulated Async Decision",
                description="Verification transitioned asynchronously to approved, manual_review, or rejected.",
                completed=len(completed) > 0,
            ),
            OnboardingStep(
                key="signed_webhook",
                title="Verify Signed Webhook Delivery",
                description="At least one HMAC-SHA256 signed webhook acknowledged with 2xx.",
                completed=delivered_count > 0,
            ),
            OnboardingStep(
                key="failure_recovery",
                title="Exercise Retry or Dead-Letter Recovery",
                description="Observed backoff retry, dead-letter triage, or manual replay.",
                completed=(retrying_count + dead_letter_count + manual_retry_count) > 0
                or any(d.attempt_count > 1 for d in deliveries),
            ),
        ]
        completed_steps = sum(1 for step in onboarding_steps if step.completed)
        onboarding_progress_pct = int((completed_steps / len(onboarding_steps)) * 100)

        incidents = [
            IncidentSummary(
                delivery_id=d.id,
                verification_id=d.verification_id,
                destination_url=d.destination_url,
                status=d.status,
                error_classification=d.last_error_classification,
                error_message=d.last_error_message,
                remediation_hint=d.remediation_hint,
                attempt_count=d.attempt_count,
                updated_at=d.updated_at,
            )
            for d in deliveries
            if d.status in ("retrying", "dead_letter")
        ][:5]

        if dead_letter_count > 0:
            health = "action_required"
        elif retrying_count > 0:
            health = "degraded"
        else:
            health = "healthy"

        return IntegrationMetricsResponse(
            simulation_banner="SANDBOX / SIMULATED DATA — Synthetic integration telemetry only. Not affiliated with any real KYC provider.",
            total_requests=total_requests,
            completed_requests=len(completed),
            processing_requests=processing_requests,
            completion_rate_pct=completion_rate,
            decisions=decisions,
            webhook_deliveries=total_deliveries,
            webhook_success_rate_pct=webhook_success_rate,
            avg_webhook_latency_ms=avg_latency_ms,
            webhook_statuses=WebhookStatusDistribution(
                delivered=delivered_count,
                retrying=retrying_count,
                dead_letter=dead_letter_count,
                pending=pending_count,
            ),
            onboarding_progress_pct=onboarding_progress_pct,
            onboarding_steps=onboarding_steps,
            recent_incidents=incidents,
            integration_health=health,
        )
