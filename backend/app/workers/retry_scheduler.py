"""Background retry scheduler for exponential-backoff webhook delivery."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.repositories.webhook_repo import WebhookDeliveryRepository
from app.services.webhook_service import WebhookService

logger = logging.getLogger("verifyflow.worker")


async def run_due_retries_once(
    db: Session | None = None,
    *,
    http_client: httpx.AsyncClient | None = None,
) -> int:
    """Process all webhook deliveries whose next_retry_at has arrived."""
    owns_session = db is None
    session = db if db is not None else SessionLocal()
    processed = 0
    try:
        repo = WebhookDeliveryRepository(session)
        due = repo.list_due_retries(datetime.now(timezone.utc))
        if not due:
            return 0
        service = WebhookService(session)
        for delivery in due:
            try:
                await service.dispatch_delivery(
                    delivery.id, actor="retry_worker", http_client=http_client
                )
                processed += 1
            except Exception as exc:
                logger.exception("Failed dispatching retry for delivery %s: %s", delivery.id, exc)
        return processed
    finally:
        if owns_session:
            session.close()


class RetryScheduler:
    """Lightweight asyncio poller suitable for single-node Docker Compose & local runs."""

    def __init__(self) -> None:
        self._task: asyncio.Task[None] | None = None
        self._stop_event = asyncio.Event()

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._loop(), name="verifyflow-retry-scheduler")

    async def stop(self) -> None:
        if not self.is_running:
            return
        self._stop_event.set()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _loop(self) -> None:
        poll_seconds = get_settings().webhook_retry_poll_seconds
        while not self._stop_event.is_set():
            try:
                await run_due_retries_once()
            except Exception as exc:
                logger.exception("Retry scheduler loop error: %s", exc)
            try:
                await asyncio.wait_for(self._stop_event.wait(), timeout=poll_seconds)
            except asyncio.TimeoutError:
                continue


retry_scheduler = RetryScheduler()
