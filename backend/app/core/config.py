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
    database_backend: str
    mongo_url: str | None
    db_name: str
    sqlite_database_path: Path
    cors_origins: list[str]
    storage_dir: Path
    max_upload_mb: int
    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    auth_enabled: bool = False
    auth_jwt_secret: str | None = None


def load_settings() -> Settings:
    app_env = os.environ.get("APP_ENV", "development").strip()
    auth_setting = os.environ.get("AUTH_ENABLED")
    auth_enabled = (
        auth_setting.strip().lower() in ("1", "true", "yes", "on")
        if auth_setting is not None
        else app_env.lower() in ("production", "prod")
    )
    auth_jwt_secret = os.environ.get("AUTH_JWT_SECRET") or None
    if auth_enabled:
        if auth_jwt_secret is None:
            raise RuntimeError("Authentication is enabled but missing: AUTH_JWT_SECRET")
        if len(auth_jwt_secret.encode("utf-8")) < 32:
            raise RuntimeError("AUTH_JWT_SECRET must contain at least 32 bytes.")

    backend = os.environ.get("DATABASE_BACKEND", "mongodb").strip().lower()
    if backend not in ("mongodb", "sqlite"):
        raise RuntimeError("DATABASE_BACKEND must be either 'mongodb' or 'sqlite'.")
    mongo_url = os.environ.get("MONGO_URL") if backend == "mongodb" else None
    db_name = os.environ.get("DB_NAME", "") if backend == "mongodb" else ""
    if backend == "mongodb" and not mongo_url:
        raise RuntimeError("Missing required environment variable: MONGO_URL")
    if backend == "mongodb" and not db_name:
        raise RuntimeError("Missing required environment variable: DB_NAME")

    storage = Path(_required("STORAGE_DIR"))
    if not storage.is_absolute():
        storage = Path(__file__).resolve().parents[2] / storage
    sqlite_path = Path(os.environ.get("SQLITE_DATABASE_PATH", "storage/circuit_demo.sqlite3"))
    if not sqlite_path.is_absolute():
        sqlite_path = Path(__file__).resolve().parents[2] / sqlite_path
    return Settings(
        app_name="CIRCUIT",
        app_env=app_env,
        api_version="2.0.0-phase4",
        database_backend=backend,
        mongo_url=mongo_url,
        db_name=db_name,
        sqlite_database_path=sqlite_path,
        cors_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()],
        storage_dir=storage,
        max_upload_mb=int(os.environ.get("MAX_UPLOAD_MB", "50")),
        groq_api_key=os.environ.get("GROQ_API_KEY") or None,
        groq_model=os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile").strip(),
        auth_enabled=auth_enabled,
        auth_jwt_secret=auth_jwt_secret,
    )


settings = load_settings()
