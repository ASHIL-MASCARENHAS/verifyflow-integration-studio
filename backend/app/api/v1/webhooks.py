"""Webhook delivery, attempt inspection, manual retry, and signature verification endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import require_partner
from app.core.exceptions import NotFoundError
from app.core.security import canonical_json, parse_signature_header, verify_webhook_signature
from app.db.session import get_db
from app.models.entities import ApiClient
from app.repositories.webhook_repo import WebhookDeliveryRepository
from app.schemas.common import ErrorResponse
from app.schemas.webhook import (
    ManualRetryResponse,
    VerifySignatureRequest,
    VerifySignatureResponse,
    WebhookDeliveryListResponse,
    WebhookDeliveryResponse,
)
from app.services.webhook_service import WebhookService

router = APIRouter(tags=["Webhooks"])

COMMON_ERRORS = {
    401: {"model": ErrorResponse, "description": "Missing or invalid X-API-Key"},
}


@router.get(
    "/webhook-deliveries",
    response_model=WebhookDeliveryListResponse,
    summary="List webhook deliveries with attempt history",
    responses=COMMON_ERRORS,
)
def list_deliveries(
    status_filter: str | None = Query(default=None, alias="status"),
    verification_id: str | None = Query(default=None),
    error_classification: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> WebhookDeliveryListResponse:
    repo = WebhookDeliveryRepository(db)
    items, total = repo.list_for_client(
        client.id,
        status=status_filter,
        verification_id=verification_id,
        error_classification=error_classification,
        limit=limit,
        offset=offset,
    )
    return WebhookDeliveryListResponse(
        items=[WebhookDeliveryResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/webhook-deliveries/{delivery_id}",
    response_model=WebhookDeliveryResponse,
    summary="Inspect a single webhook delivery and all HTTP attempts",
    responses={
        **COMMON_ERRORS,
        404: {"model": ErrorResponse, "description": "Webhook delivery not found"},
    },
)
def get_delivery(
    delivery_id: str,
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> WebhookDeliveryResponse:
    repo = WebhookDeliveryRepository(db)
    delivery = repo.get_by_id_for_client(delivery_id, client.id)
    if delivery is None:
        raise NotFoundError("WebhookDelivery", delivery_id)
    return WebhookDeliveryResponse.model_validate(delivery)


@router.post(
    "/webhook-deliveries/{delivery_id}/retry",
    response_model=ManualRetryResponse,
    summary="Manually trigger an immediate webhook delivery retry",
    responses={
        **COMMON_ERRORS,
        404: {"model": ErrorResponse, "description": "Webhook delivery not found"},
    },
)
async def retry_delivery(
    delivery_id: str,
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> ManualRetryResponse:
    service = WebhookService(db)
    updated = await service.manual_retry(delivery_id, client.id, actor=f"operator:{client.id}")
    return ManualRetryResponse(
        delivery=WebhookDeliveryResponse.model_validate(updated),
        message=f"Manual retry executed; delivery status is now '{updated.status}'.",
    )


@router.post(
    "/webhooks/verify-signature",
    response_model=VerifySignatureResponse,
    summary="Verify an X-VerifyFlow-Signature header against a webhook payload",
    responses=COMMON_ERRORS,
)
def verify_signature(
    body: VerifySignatureRequest,
    client: ApiClient = Depends(require_partner),
) -> VerifySignatureResponse:
    secret = body.secret or client.webhook_signing_secret
    raw_bytes = canonical_json(body.payload).encode("utf-8")
    ts, _ = parse_signature_header(body.signature_header)
    valid, reason = verify_webhook_signature(
        secret=secret,
        body=raw_bytes,
        signature_header=body.signature_header,
        tolerance_seconds=body.tolerance_seconds,
    )
    return VerifySignatureResponse(valid=valid, reason=reason, timestamp=ts)
