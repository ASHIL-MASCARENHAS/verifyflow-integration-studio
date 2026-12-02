"""Verification request endpoints (/v1/verifications)."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import require_partner
from app.core.logging import correlation_id_var
from app.db.session import get_db
from app.models.entities import ApiClient
from app.repositories.verification_repo import VerificationRepository
from app.schemas.common import ErrorResponse
from app.schemas.verification import (
    AuditEventResponse,
    VerificationCreate,
    VerificationListResponse,
    VerificationResponse,
)
from app.services.verification_service import VerificationService, process_verification_async

router = APIRouter(prefix="/verifications", tags=["Verifications"])

COMMON_AUTH_ERRORS = {
    401: {"model": ErrorResponse, "description": "Missing or invalid X-API-Key"},
}


@router.post(
    "",
    response_model=VerificationResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Create an asynchronous simulated verification request",
    responses={
        **COMMON_AUTH_ERRORS,
        409: {
            "model": ErrorResponse,
            "description": "Idempotency-Key reused with a different payload",
        },
        422: {
            "model": ErrorResponse,
            "description": "Schema validation or synthetic-only policy error",
        },
    },
)
async def create_verification(
    payload: VerificationCreate,
    background: BackgroundTasks,
    response: Response,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=1,
        max_length=128,
        description="Client-generated unique key ensuring safe retries without duplicate checks.",
    ),
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> VerificationResponse:
    service = VerificationService(db)
    verification, is_replay = service.create_verification(
        client=client,
        payload=payload,
        idempotency_key=idempotency_key.strip(),
        correlation_id=correlation_id_var.get("-"),
    )
    if is_replay:
        response.headers["X-Idempotent-Replay"] = "true"
    else:
        response.headers["X-Idempotent-Replay"] = "false"
        background.add_task(process_verification_async, verification.id)

    return VerificationResponse.model_validate(verification)


@router.get(
    "",
    response_model=VerificationListResponse,
    summary="List and filter verification requests",
    responses=COMMON_AUTH_ERRORS,
)
def list_verifications(
    search: str | None = Query(default=None, description="Match request ID, customer_reference, or idempotency_key"),
    status_filter: str | None = Query(default=None, alias="status"),
    decision: str | None = Query(default=None),
    simulated_risk: str | None = Query(default=None),
    country_code: str | None = Query(default=None, min_length=2, max_length=2),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> VerificationListResponse:
    repo = VerificationRepository(db)
    items, total = repo.list_for_client(
        client.id,
        search=search,
        status=status_filter,
        decision=decision,
        simulated_risk=simulated_risk,
        country_code=country_code,
        limit=limit,
        offset=offset,
    )
    return VerificationListResponse(
        items=[VerificationResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{request_id}",
    response_model=VerificationResponse,
    summary="Get verification request details",
    responses={
        **COMMON_AUTH_ERRORS,
        404: {"model": ErrorResponse, "description": "Verification not found"},
    },
)
def get_verification(
    request_id: str,
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> VerificationResponse:
    service = VerificationService(db)
    verification = service.get_verification(request_id, client.id)
    return VerificationResponse.model_validate(verification)


@router.get(
    "/{request_id}/events",
    response_model=list[AuditEventResponse],
    summary="Get chronological audit timeline for a verification request",
    responses={
        **COMMON_AUTH_ERRORS,
        404: {"model": ErrorResponse, "description": "Verification not found"},
    },
)
def get_verification_events(
    request_id: str,
    client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> list[AuditEventResponse]:
    service = VerificationService(db)
    events = service.get_timeline(request_id, client.id)
    return [AuditEventResponse.model_validate(evt) for evt in events]
