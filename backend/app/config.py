"""Application settings loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = "Learn AI Academy — WhatsApp RAG & Booking SaaS"
    app_version: str = "1.0.0"
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./learnai_rag_saas.db")
    jwt_secret: str = os.getenv("JWT_SECRET", "learnai-dev-jwt-secret-change-in-production")
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    daily_usd_budget: float = float(os.getenv("DAILY_USD_BUDGET", "5.00"))
    n8n_webhook_secret: str = os.getenv("N8N_WEBHOOK_SECRET", "learnai-n8n-webhook-secret")
    cors_origins: str = os.getenv("CORS_ORIGINS", "*")
    auto_seed: bool = os.getenv("AUTO_SEED", "true").lower() in {"1", "true", "yes"}


def get_settings() -> Settings:
    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./learnai_rag_saas.db"),
        jwt_secret=os.getenv("JWT_SECRET", "learnai-dev-jwt-secret-change-in-production"),
        jwt_expire_minutes=int(os.getenv("JWT_EXPIRE_MINUTES", "720")),
        daily_usd_budget=float(os.getenv("DAILY_USD_BUDGET", "5.00")),
        n8n_webhook_secret=os.getenv("N8N_WEBHOOK_SECRET", "learnai-n8n-webhook-secret"),
        cors_origins=os.getenv("CORS_ORIGINS", "*"),
        auto_seed=os.getenv("AUTO_SEED", "true").lower() in {"1", "true", "yes"},
    )
