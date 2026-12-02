"""Shared pytest fixtures for isolated DB and FastAPI testing."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.db.base import Base
from app.db.seed import ensure_default_client
import app.db.session as db_session_mod
from app.db.session import SessionLocal, configure_database


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_verifyflow.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("SEED_DEMO_DATA", "false")
    monkeypatch.setenv("SIMULATED_PROCESSING_DELAY_MS", "0")
    monkeypatch.setenv("WEBHOOK_MAX_ATTEMPTS", "3")
    monkeypatch.setenv("WEBHOOK_BACKOFF_BASE_SECONDS", "5")
    monkeypatch.setenv("PARTNER_API_KEY", "demo_partner_key_change_me")
    monkeypatch.setenv("WEBHOOK_SIGNING_SECRET", "demo_webhook_secret_change_me")

    get_settings.cache_clear()
    configure_database(db_url)
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=db_session_mod.engine)
    with SessionLocal() as db:
        ensure_default_client(db)

    yield db_url

    db_session_mod.engine.dispose()
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env, monkeypatch: pytest.MonkeyPatch):
    # Prevent background tasks from hitting real external URLs during API tests
    async def noop_dispatch(self, delivery_id: str, *, actor: str = "worker", http_client=None):
        return self.repo.get_by_id(delivery_id)

    monkeypatch.setattr(
        "app.services.webhook_service.WebhookService.dispatch_delivery",
        noop_dispatch,
    )
    from app.main import create_app

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def db_session(isolated_env):
    with SessionLocal() as session:
        yield session
