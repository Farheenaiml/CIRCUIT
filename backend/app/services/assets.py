from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Query
from pydantic import BaseModel

from app.contracts.assets import Asset, AssetStatus, MaintenanceEvent
from app.contracts.common import DataOrigin, Page
from app.core.db import Col, get_db
from app.core.errors import NotFound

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
