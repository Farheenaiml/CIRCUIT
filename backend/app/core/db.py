from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from app.core.config import settings

_client: AsyncIOMotorClient | None = None


def get_db() -> AsyncIOMotorDatabase:
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(settings.mongo_url)
    return _client[settings.db_name]


def close_db() -> None:
    global _client
    if _client is not None:
        _client.close()
        _client = None


class Col:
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


async def ensure_indexes() -> None:
    db = get_db()
    await db[Col.ASSETS].create_index("id", unique=True)
    await db[Col.CASES].create_index("id", unique=True)
    await db[Col.EVIDENCE].create_index("evidence_id", unique=True)
    await db[Col.EVIDENCE].create_index("case_id")
    await db[Col.HYPOTHESES].create_index("case_id")
    await db[Col.SERIES].create_index([("asset_id", 1), ("dataset_id", 1), ("sensor_key", 1)])
    await db[Col.DATASETS].create_index("id", unique=True)
    await db[Col.VERSIONS].create_index("dataset_id")
