"""Repository for API client persistence and lookup."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import ApiClient


class ApiClientRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_key_hash(self, key_hash: str) -> ApiClient | None:
        stmt = select(ApiClient).where(ApiClient.key_hash == key_hash)
        return self.db.scalar(stmt)

    def get_by_id(self, client_id: str) -> ApiClient | None:
        return self.db.get(ApiClient, client_id)

    def list_all(self) -> list[ApiClient]:
        stmt = select(ApiClient).order_by(ApiClient.created_at.asc())
        return list(self.db.scalars(stmt).all())

    def create(self, client: ApiClient) -> ApiClient:
        self.db.add(client)
        self.db.flush()
        return client
