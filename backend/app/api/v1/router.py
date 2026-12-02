"""Version 1 API router aggregation."""
from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import clients, integration, verifications, webhooks

v1_router = APIRouter()
v1_router.include_router(verifications.router)
v1_router.include_router(webhooks.router)
v1_router.include_router(integration.router)
v1_router.include_router(clients.router)
