"""Dashboard aggregates. Counts are computed live from stored (seeded) records; nothing is randomised."""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter
from pydantic import BaseModel

from app.contracts.evidence import AnomalyInterval
from app.contracts.investigation import CaseSummary, InvestigationCase, TimelineEvent
from app.core.db import Col, get_db
from app.services.investigations import list_case_summaries

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


class ActivityItem(TimelineEvent):
    case_id: str


class AssetThumb(BaseModel):
    id: str
    tag: str
    name: str
    status: str
    image_key: str
    criticality: str


class DashboardSummary(BaseModel):
    total_assets: int
    open_investigations: int
    assets_needing_attention: int
    total_evidence_items: int
    downtime_hours_open: float
    status_counts: dict[str, int]
    latest_anomalies: list[AnomalyInterval]
    recent_investigations: list[CaseSummary]
    activity: list[ActivityItem]
    attention_assets: list[AssetThumb]
    featured_case_id: Optional[str]
    data_origin: str
    seed_version: Optional[str]
    generated_at: datetime


@router.get("/summary", response_model=DashboardSummary, summary="Command center aggregates")
async def summary():
    db = get_db()
    assets = await db[Col.ASSETS].find({}).to_list(1000)
    status_counts = {s: 0 for s in ("operational", "attention", "critical", "offline")}
    for a in assets:
        status_counts[a["status"]] = status_counts.get(a["status"], 0) + 1
    cases = [InvestigationCase.from_mongo(c) for c in await db[Col.CASES].find({}).to_list(500)]
    open_cases = [c for c in cases if c.status in ("open", "in_review")]
    activity = sorted((ActivityItem(**e.model_dump(), case_id=c.id) for c in cases for e in c.timeline), key=lambda x: x.at, reverse=True)
    anomalies = [AnomalyInterval.from_mongo(d) for d in await db[Col.ANOMALIES].find({"label": "abnormal", "method": "seeded_label"}).sort("start", -1).to_list(6)]
    meta = await db[Col.META].find_one({"key": "seed"})
    attention = [AssetThumb(**{k: a[k] for k in AssetThumb.model_fields}) for a in assets if a["status"] in ("attention", "critical")]
    featured = next((c.id for c in sorted(open_cases, key=lambda c: c.opened_at, reverse=True) if c.severity == "critical"), None)
    all_synthetic = all(a.get("synthetic") for a in assets) and all(c.synthetic for c in cases)
    return DashboardSummary(
        total_assets=len(assets), open_investigations=len(open_cases),
        assets_needing_attention=status_counts["attention"] + status_counts["critical"],
        total_evidence_items=await db[Col.EVIDENCE].count_documents({}),
        downtime_hours_open=sum(c.downtime_hours or 0 for c in open_cases), status_counts=status_counts,
        latest_anomalies=anomalies, recent_investigations=(await list_case_summaries())[:5], activity=activity[:10],
        attention_assets=attention, featured_case_id=featured,
        data_origin="synthetic_seed" if all_synthetic else "mixed", seed_version=meta.get("version") if meta else None,
        generated_at=datetime.now().astimezone())
