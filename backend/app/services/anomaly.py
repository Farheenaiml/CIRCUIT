"""Anomaly boundary. Phase 1 serves SEEDED interval labels only; detectors arrive in Phase 3."""
from typing import Optional

from fastapi import APIRouter

from app.contracts.common import Page
from app.contracts.evidence import AnomalyInterval
from app.core.db import Col, get_db

router = APIRouter(prefix="/anomaly", tags=["anomaly"])


@router.get("/intervals", response_model=Page[AnomalyInterval], summary="List labelled anomaly intervals")
async def list_intervals(case_id: Optional[str] = None, asset_id: Optional[str] = None, label: Optional[str] = None, limit: int = 100):
    q: dict = {}
    if case_id:
        q["case_id"] = case_id
    if asset_id:
        q["asset_id"] = asset_id
    if label:
        q["label"] = label
    items = [AnomalyInterval.from_mongo(d) for d in await get_db()[Col.ANOMALIES].find(q).sort("start", -1).to_list(limit)]
    return Page[AnomalyInterval](items=items, total=len(items))
