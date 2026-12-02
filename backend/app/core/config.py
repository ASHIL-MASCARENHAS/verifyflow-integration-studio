"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "VerifyFlow Integration Studio"
    app_version: str = "1.0.0"
    app_env: str = "development"
    log_level: str = "INFO"
    api_v1_prefix: str = "/v1"

    partner_api_key: str = "demo_partner_key_change_me"
    webhook_signing_secret: str = "demo_webhook_secret_change_me"

    database_url: str = "sqlite:///./verifyflow.db"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    simulated_processing_delay_ms: int = Field(default=150, ge=0, le=10000)
    webhook_timeout_seconds: float = Field(default=5.0, gt=0.1, le=60.0)
    webhook_max_attempts: int = Field(default=3, ge=1, le=10)
    webhook_backoff_base_seconds: int = Field(default=5, ge=1, le=300)
    webhook_retry_poll_seconds: float = Field(default=2.0, gt=0.1, le=60.0)
    seed_demo_data: bool = True
    webhook_receiver_url: str = "http://localhost:8001"

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
