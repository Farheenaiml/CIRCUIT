from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel

from app.contracts.common import ModuleStatus
from app.core.config import settings
from app.core.db import Col, get_db
from app.seed.loader import load_seed
from app.services.planned import MODULES

router = APIRouter(tags=["system"])


class Health(BaseModel):
    status: str
    database: str
    version: str
    time: datetime


class PublicConfig(BaseModel):
    app_name: str
    app_env: str
    api_version: str
    database_engine: str
    database_name: str
    storage_backend: str
    max_upload_mb: int
    seed_version: str | None
    seed: int | None


@router.get("/health", response_model=Health, summary="Service health")
async def health():
    try:
        await get_db().command("ping")
        db_state = "ok"
    except Exception:
        db_state = "unreachable"
    return Health(status="ok" if db_state == "ok" else "degraded", database=db_state, version=settings.api_version,
                  time=datetime.now(timezone.utc))


@router.get("/system/config", response_model=PublicConfig, summary="Non-secret runtime configuration")
async def config():
    meta = await get_db()[Col.META].find_one({"key": "seed"}) or {}
    return PublicConfig(app_name=settings.app_name, app_env=settings.app_env, api_version=settings.api_version,
                        database_engine="SQLite" if settings.database_backend == "sqlite" else "MongoDB",
                        database_name=settings.sqlite_database_path.name if settings.database_backend == "sqlite" else settings.db_name,
                        storage_backend="local_filesystem",
                        max_upload_mb=settings.max_upload_mb, seed_version=meta.get("version"), seed=meta.get("seed"))


@router.get("/system/modules", response_model=list[ModuleStatus], summary="Service boundaries and their phase")
async def modules():
    return MODULES


@router.post("/system/seed/reload", summary="Reload the SYNTHETIC seed (replaces seeded records only)")
async def reload_seed():
    return await load_seed(force=True)
