import logging
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.db import close_db, ensure_indexes
from app.core.errors import register_error_handlers
from app.core.workspace import DEMO_WORKSPACE, use_workspace
from app.seed.loader import load_seed
from app.services import agents, anomaly, assistant, assets, auth, benchmark, counterfactual, dashboard, evidence, ingestion, investigations, ledger, rca, replay, reporting, stability, system
from app.services.planned import PLANNED_ROUTERS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    await ensure_indexes()
    if settings.auth_enabled:
        with use_workspace(DEMO_WORKSPACE):
            await ensure_indexes()
            await load_seed()
            if settings.database_backend == "sqlite":
                await ledger.initialize_seeded_ledger()
    else:
        await load_seed()
        if settings.database_backend == "sqlite":
            await ledger.initialize_seeded_ledger()
    yield
    close_db()


app = FastAPI(title="CIRCUIT API", version=settings.api_version, lifespan=lifespan,
              description="CIRCUIT — The Flight Recorder for Machine Downtime. Phase 4 verification build.",
              docs_url="/api/docs", redoc_url="/api/redoc", openapi_url="/api/openapi.json")

api = APIRouter(prefix="/api")
for module in (auth, system, assistant, dashboard, assets, ingestion, investigations, evidence, anomaly, rca, counterfactual, agents, ledger, replay, stability, reporting, benchmark):
    api.include_router(module.router)
for r in PLANNED_ROUTERS:
    api.include_router(r)
app.include_router(api)

app.add_middleware(auth.AuthenticationMiddleware)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=settings.cors_origins != ["*"],
                   allow_methods=["*"], allow_headers=["*"])
register_error_handlers(app)
