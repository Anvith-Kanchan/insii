"""Environment-backed configuration for Insii."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Insii")
    app_env: str = os.getenv("APP_ENV", "development")
    secret_key: str = os.getenv("APP_SECRET_KEY", "dev-only-change-this-before-deploying")
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{ROOT / 'storage' / 'insii.db'}")
    storage_dir: Path = Path(os.getenv("STORAGE_DIR", str(ROOT / "storage" / "objects")))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "20"))
    max_pdf_pages: int = int(os.getenv("MAX_PDF_PAGES", "120"))
    seed_demo: bool = _bool("SEED_DEMO", os.getenv("APP_ENV", "development") != "production")
    demo_policyholder_email: str = os.getenv("DEMO_POLICYHOLDER_EMAIL", "policyholder@insii.demo")
    demo_policyholder_password: str = os.getenv("DEMO_POLICYHOLDER_PASSWORD", "InsiiDemo2026!")
    demo_reviewer_email: str = os.getenv("DEMO_REVIEWER_EMAIL", "reviewer@insii.demo")
    demo_reviewer_password: str = os.getenv("DEMO_REVIEWER_PASSWORD", "InsiiReview2026!")
    session_https_only: bool = _bool("SESSION_HTTPS_ONLY", False)
    ai_base_url: str = os.getenv("AI_BASE_URL", "").rstrip("/")
    ai_api_key: str = os.getenv("AI_API_KEY", "")
    ai_model: str = os.getenv("AI_MODEL", "")
    ai_timeout_seconds: float = float(os.getenv("AI_TIMEOUT_SECONDS", "15"))
    app_url: str = os.getenv("APP_URL", "http://localhost:8000")


settings = Settings()
