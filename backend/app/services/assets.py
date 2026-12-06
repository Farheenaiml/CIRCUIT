from datetime import datetime
from typing import Optional
import uuid

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.contracts.assets import Asset, AssetStatus, MaintenanceEvent, MaintenanceEventIn
from app.contracts.common import DataOrigin, Page
from app.core.db import Col, get_db, transaction
from app.core.errors import AppError, NotFound

router = APIRouter(prefix="/assets", tags=["assets"])


class SeriesChannel(BaseModel):
    sensor_key: str
    unit: str
    values: list[Optional[float]]


class AssetSeries(BaseModel):
    asset_id: str
    dataset_id: str
    origin: DataOrigin
    timestamps: list[datetime]
    channels: list[SeriesChannel]
    downsample_step: int


async def get_asset_or_404(asset_id: str) -> Asset:
    asset = Asset.from_mongo(await get_db()[Col.ASSETS].find_one({"id": asset_id}))
    if not asset:
        raise NotFound("asset", asset_id)
    return asset


@router.get("", response_model=Page[Asset], summary="List assets")
async def list_assets(status: Optional[AssetStatus] = None, q: Optional[str] = None):
    query: dict = {}
    if status:
        query["status"] = status
    if q:
        query["$or"] = [{"name": {"$regex": q, "$options": "i"}}, {"tag": {"$regex": q, "$options": "i"}}]
    docs = await get_db()[Col.ASSETS].find(query).sort("tag", 1).to_list(500)
    items = [Asset.from_mongo(d) for d in docs]
    return Page[Asset](items=items, total=len(items))


@router.get("/{asset_id}", response_model=Asset, summary="Asset detail")
async def get_asset(asset_id: str):
    return await get_asset_or_404(asset_id)


async def _store_maintenance(asset_id: str, req: MaintenanceEventIn, inspection: bool) -> MaintenanceEvent:
    db = get_db()
    await get_asset_or_404(asset_id)
    if inspection != (req.event_type == "inspection"):
        expected = "inspection" if inspection else "a non-inspection maintenance type"
        raise AppError(422, "record_type_mismatch", f"This endpoint accepts only {expected} records.")

    case = None
    if req.case_id:
        case = await db[Col.CASES].find_one({"id": req.case_id})
        if not case:
            raise NotFound("investigation", req.case_id)
        if case["asset_id"] != asset_id:
            raise AppError(422, "asset_case_mismatch", "The investigation belongs to a different asset.")

    dataset_version_id = req.dataset_version_id
    if dataset_version_id:
        version = await db[Col.VERSIONS].find_one({"id": dataset_version_id})
        if not version:
            raise NotFound("dataset_version", dataset_version_id)
        dataset = await db[Col.DATASETS].find_one({"id": version["dataset_id"]})
        if not dataset or dataset.get("asset_id") != asset_id:
            raise AppError(422, "asset_dataset_mismatch", "The dataset version is not associated with this asset.")
        if case and case.get("dataset_id") != version["dataset_id"]:
            raise AppError(422, "case_dataset_mismatch", "The dataset version does not belong to this investigation.")

    record_id = req.id or f"MR-{uuid.uuid4().hex[:8].upper()}"
    if await db[Col.MAINTENANCE].find_one({"id": record_id}):
        raise AppError(409, "record_id_exists", f"Maintenance record '{record_id}' already exists.")
    event = MaintenanceEvent(
        id=record_id, asset_id=asset_id, performed_at=req.performed_at, work_order=req.work_order,
        event_type=req.event_type, description=req.description, technician=req.technician, parts=req.parts,
        case_id=req.case_id, dataset_version_id=dataset_version_id, synthetic=req.synthetic, provenance=req.provenance,
    )
    async with transaction(db):
        await db[Col.MAINTENANCE].insert_one(event.to_mongo())
    return event


@router.post("/{asset_id}/maintenance", response_model=MaintenanceEvent, status_code=201, summary="Ingest an asset maintenance record")
async def ingest_maintenance(asset_id: str, req: MaintenanceEventIn):
    if req.event_type == "inspection":
        raise AppError(422, "record_type_mismatch", "Use the inspections endpoint for inspection findings.")
    return await _store_maintenance(asset_id, req, inspection=False)


@router.post("/{asset_id}/inspections", response_model=MaintenanceEvent, status_code=201, summary="Ingest an asset inspection finding")
async def ingest_inspection(asset_id: str, req: MaintenanceEventIn):
    return await _store_maintenance(asset_id, req, inspection=True)


@router.get("/{asset_id}/series", response_model=AssetSeries, summary="Sensor series for an asset")
async def get_series(asset_id: str, sensors: Optional[str] = None, max_points: int = Query(600, ge=10, le=5000)):
    await get_asset_or_404(asset_id)
    query: dict = {"asset_id": asset_id}
    if sensors:
        query["sensor_key"] = {"$in": [s.strip() for s in sensors.split(",") if s.strip()]}
    docs = await get_db()[Col.SERIES].find(query).to_list(50)
    if not docs:
        raise NotFound("series", asset_id)
    n = len(docs[0]["timestamps"])
    step = max(1, -(-n // max_points))
    return AssetSeries(asset_id=asset_id, dataset_id=docs[0]["dataset_id"], origin=docs[0]["origin"],
                       timestamps=docs[0]["timestamps"][::step], downsample_step=step,
                       channels=[SeriesChannel(sensor_key=d["sensor_key"], unit=d["unit"], values=d["values"][::step]) for d in docs])


@router.get("/{asset_id}/maintenance", response_model=Page[MaintenanceEvent], summary="Maintenance history")
async def get_maintenance(asset_id: str):
    await get_asset_or_404(asset_id)
    docs = await get_db()[Col.MAINTENANCE].find({"asset_id": asset_id}).sort("performed_at", -1).to_list(500)
    items = [MaintenanceEvent.from_mongo(d) for d in docs]
    return Page[MaintenanceEvent](items=items, total=len(items))
