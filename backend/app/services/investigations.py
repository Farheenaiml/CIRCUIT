from typing import Optional

from fastapi import APIRouter

from app.contracts.assets import Asset, MaintenanceEvent
from app.contracts.common import Page
from app.contracts.evidence import AnomalyInterval, EvidenceItem
from app.contracts.investigation import CaseDetail, CaseStatus, CaseSummary, Hypothesis, InvestigationCase
from app.core.db import Col, get_db
from app.core.errors import NotFound

router = APIRouter(prefix="/investigations", tags=["investigations"])


async def get_case_or_404(case_id: str) -> InvestigationCase:
    case = InvestigationCase.from_mongo(await get_db()[Col.CASES].find_one({"id": case_id}))
    if not case:
        raise NotFound("investigation", case_id)
    return case


async def list_case_summaries(status: Optional[str] = None, limit: int = 200) -> list[CaseSummary]:
    db = get_db()
    q = {"status": status} if status else {}
    cases = [InvestigationCase.from_mongo(d) for d in await db[Col.CASES].find(q).sort("opened_at", -1).to_list(limit)]
    names = {a["id"]: a["name"] for a in await db[Col.ASSETS].find({}, {"id": 1, "name": 1}).to_list(1000)}
    out = []
    for c in cases:
        out.append(CaseSummary(id=c.id, title=c.title, asset_id=c.asset_id, asset_name=names.get(c.asset_id, c.asset_id),
                               status=c.status, severity=c.severity, opened_at=c.opened_at, downtime_hours=c.downtime_hours,
                               hypothesis_count=await db[Col.HYPOTHESES].count_documents({"case_id": c.id}),
                               evidence_count=await db[Col.EVIDENCE].count_documents({"case_id": c.id}), synthetic=c.synthetic))
    return out


@router.get("", response_model=Page[CaseSummary], summary="List investigation cases")
async def list_cases(status: Optional[CaseStatus] = None):
    items = await list_case_summaries(status)
    return Page[CaseSummary](items=items, total=len(items))


@router.get("/{case_id}", response_model=CaseDetail, summary="Investigation workspace payload")
async def get_case(case_id: str):
    db = get_db()
    case = await get_case_or_404(case_id)
    asset = Asset.from_mongo(await db[Col.ASSETS].find_one({"id": case.asset_id}))
    hyps = [Hypothesis.from_mongo(d) for d in await db[Col.HYPOTHESES].find({"case_id": case_id}).sort("prior_score", -1).to_list(100)]
    ev = [EvidenceItem.from_mongo(d) for d in await db[Col.EVIDENCE].find({"case_id": case_id}).sort("evidence_id", 1).to_list(1000)]
    an = [AnomalyInterval.from_mongo(d) for d in await db[Col.ANOMALIES].find({"case_id": case_id, "method": "seeded_label"}).sort("start", 1).to_list(500)]
    mt = [MaintenanceEvent.from_mongo(d) for d in await db[Col.MAINTENANCE].find({"asset_id": case.asset_id}).sort("performed_at", 1).to_list(500)]
    return CaseDetail(case=case, asset=asset, hypotheses=hyps, evidence=ev, anomalies=an, maintenance=mt)


@router.get("/{case_id}/hypotheses", response_model=Page[Hypothesis], summary="Candidate causes for a case")
async def get_hypotheses(case_id: str):
    await get_case_or_404(case_id)
    items = [Hypothesis.from_mongo(d) for d in await get_db()[Col.HYPOTHESES].find({"case_id": case_id}).sort("prior_score", -1).to_list(100)]
    return Page[Hypothesis](items=items, total=len(items))
