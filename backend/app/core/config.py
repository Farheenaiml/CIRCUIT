import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _required(key: str) -> str:
    value = os.environ.get(key)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {key}")
    return value


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_env: str
    api_version: str
    mongo_url: str
    db_name: str
    cors_origins: list[str]
    storage_dir: Path
    max_upload_mb: int


def load_settings() -> Settings:
    storage = Path(_required("STORAGE_DIR"))
    if not storage.is_absolute():
        storage = Path(__file__).resolve().parents[2] / storage
    return Settings(
        app_name="CIRCUIT",
        app_env=os.environ.get("APP_ENV", "development"),
        api_version="2.0.0-phase1",
        mongo_url=_required("MONGO_URL"),
        db_name=_required("DB_NAME"),
        cors_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()],
        storage_dir=storage,
        max_upload_mb=int(os.environ.get("MAX_UPLOAD_MB", "50")),
    )


settings = load_settings()
