"""API dependency providers (authentication and DB session)."""
from __future__ import annotations

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.exceptions import AuthenticationError
from app.core.security import hash_api_key
from app.db.session import get_db
from app.models.entities import ApiClient
from app.repositories.client_repo import ApiClientRepository


def require_partner(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: Session = Depends(get_db),
) -> ApiClient:
    if not x_api_key or not x_api_key.strip():
        raise AuthenticationError(
            message="Missing X-API-Key header.",
            code="MISSING_API_KEY",
        )

    repo = ApiClientRepository(db)
    client = repo.get_by_key_hash(hash_api_key(x_api_key.strip()))
    if client is None:
        raise AuthenticationError(
            message="Invalid API key.",
            code="INVALID_API_KEY",
        )
    if not client.is_active:
        raise AuthenticationError(
            message="API client is disabled.",
            code="INACTIVE_CLIENT",
            remediation="Re-enable the sandbox client or generate a new sandbox key.",
        )
    return client
