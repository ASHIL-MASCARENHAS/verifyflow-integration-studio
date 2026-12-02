"""Integration health, KPI metrics, and onboarding progress endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_partner
from app.db.session import get_db
from app.models.entities import ApiClient
from app.schemas.common import ErrorResponse
from app.schemas.integration import IntegrationMetricsResponse
from app.services.metrics_service import MetricsService

router = APIRouter(prefix="/integration", tags=["Integration Health"])


@router.get(
    "/metrics",
    response_model=IntegrationMetricsResponse,
    summary="Get integration KPIs, decision distribution, onboarding checklist, and recent incidents",
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid X-API-Key"}},
)
def get_integration_metrics(
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> IntegrationMetricsResponse:
    service = MetricsService(db)
    return service.get_metrics(client.id)
