"""Sandbox API client metadata endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_partner
from app.db.session import get_db
from app.models.entities import ApiClient
from app.repositories.client_repo import ApiClientRepository
from app.schemas.common import ErrorResponse
from app.schemas.integration import ApiClientResponse

router = APIRouter(prefix="/clients", tags=["API Clients"])


@router.get(
    "",
    response_model=list[ApiClientResponse],
    summary="List sandbox API clients (key hashes and secrets are never exposed)",
    responses={401: {"model": ErrorResponse, "description": "Missing or invalid X-API-Key"}},
)
def list_clients(
    _client: ApiClient = Depends(require_partner),
    db: Session = Depends(get_db),
) -> list[ApiClientResponse]:
    repo = ApiClientRepository(db)
    return [ApiClientResponse.model_validate(c) for c in repo.list_all()]
