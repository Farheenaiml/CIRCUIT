from contextlib import asynccontextmanager
from hashlib import sha256

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings
from app.core.sqlite import SQLiteDatabase
from app.core.workspace import current_workspace_id

_client: AsyncIOMotorClient | None = None
_sqlite_dbs: dict[str, SQLiteDatabase] = {}


def _workspace_database_name(workspace_id: str) -> str:
    suffix = "demo" if workspace_id == "demo" else sha256(workspace_id.encode("ascii")).hexdigest()[:32]
    return f"{settings.db_name[:27]}_w_{suffix}"


def _workspace_sqlite_path(workspace_id: str):
    base = settings.sqlite_database_path
    suffix = "demo" if workspace_id == "demo" else sha256(workspace_id.encode("ascii")).hexdigest()[:32]
    return base.with_name(f"{base.stem}_w_{suffix}{base.suffix}")


def get_db() -> AsyncIOMotorDatabase | SQLiteDatabase:
    global _client
    workspace_id = current_workspace_id()
    if settings.database_backend == "sqlite":
        path = _workspace_sqlite_path(workspace_id) if workspace_id else settings.sqlite_database_path
        key = str(path.resolve())
        if key not in _sqlite_dbs:
            _sqlite_dbs[key] = SQLiteDatabase(path)
        return _sqlite_dbs[key]
    if _client is None:
        if settings.mongo_url is None:
            raise RuntimeError("MongoDB mode requires MONGO_URL.")
        _client = AsyncIOMotorClient(settings.mongo_url)
    if workspace_id is None:
        return _client[settings.db_name]
    return _client[_workspace_database_name(workspace_id)]


def close_db() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None
    _sqlite_dbs.clear()


@asynccontextmanager
async def transaction(db=None):
    """Use a transaction for SQLite; Motor keeps its existing non-transactional behavior."""
    database = db if db is not None else get_db()
    if settings.database_backend == "sqlite":
        async with database.transaction():
            yield
    else:
        yield


class Col:
    USERS = "users"
    ASSETS = "assets"
    SERIES = "sensor_series"
    DATASETS = "sensor_datasets"
    VERSIONS = "dataset_versions"
    QUALITY = "data_quality_reports"
    TRANSFORMS = "transformation_logs"
    ANOMALIES = "anomaly_intervals"
    MAINTENANCE = "maintenance_events"
    EVIDENCE = "evidence_items"
    HYPOTHESES = "hypotheses"
    CASES = "investigation_cases"
    REPORTS = "investigation_reports"
    META = "system_meta"
    RUNS = "detection_runs"
    RUN_SCORES = "detection_scores"
    RCA = "rca_analyses"
    SCENARIOS = "counterfactual_scenarios"
    REVIEWS = "agent_reviews"
    LEDGER = "ledger_records"


async def ensure_indexes() -> None:
    db = get_db()
    if settings.database_backend == "sqlite":
        await db.ensure_schema()
        return
    if current_workspace_id() is None:
        await db[Col.USERS].create_index("id", unique=True)
        await db[Col.USERS].create_index("email", unique=True)
    await db[Col.ASSETS].create_index("id", unique=True)
    await db[Col.CASES].create_index("id", unique=True)
    await db[Col.EVIDENCE].create_index("evidence_id", unique=True)
    await db[Col.EVIDENCE].create_index("case_id")
    await db[Col.HYPOTHESES].create_index("case_id")
    await db[Col.MAINTENANCE].create_index("asset_id")
    await db[Col.MAINTENANCE].create_index("dataset_version_id")
    await db[Col.MAINTENANCE].create_index("case_id")
    await db[Col.SERIES].create_index([("asset_id", 1), ("dataset_id", 1), ("sensor_key", 1)])
    await db[Col.DATASETS].create_index("id", unique=True)
    await db[Col.VERSIONS].create_index("dataset_id")
    await db[Col.DATASETS].create_index([("asset_id", 1), ("created_at", -1)])
    await db[Col.QUALITY].create_index("dataset_version_id")
    await db[Col.TRANSFORMS].create_index("dataset_version_id")
    await db[Col.RUNS].create_index([("dataset_id", 1), ("created_at", -1)])
    await db[Col.RUNS].create_index("case_id")
    await db[Col.RUN_SCORES].create_index("run_id")
    await db[Col.ANOMALIES].create_index("run_id")
    await db[Col.ANOMALIES].create_index("id")
    await db[Col.RCA].create_index([("case_id", 1), ("created_at", -1)])
    await db[Col.RCA].create_index("id", unique=True)
    await db[Col.SCENARIOS].create_index([("case_id", 1), ("created_at", -1)])
    await db[Col.REVIEWS].create_index([("analysis_id", 1), ("role", 1), ("created_at", -1)])
    await db[Col.LEDGER].create_index([("case_id", 1), ("sequence", 1)])
    await db[Col.LEDGER].create_index("evidence_id")
    await db[Col.RUNS].create_index("id")
    await db[Col.VERSIONS].create_index("id")
