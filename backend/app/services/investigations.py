import uuid
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, status
from pydantic import BaseModel, Field, field_validator

from app.contracts.assets import Asset, MaintenanceEvent
from app.contracts.common import Page, Provenance
from app.contracts.evidence import AnomalyInterval, EvidenceItem
from app.contracts.investigation import CaseDetail, CaseStatus, CaseSummary, Hypothesis, InvestigationCase, TimelineEvent
from app.core.db import Col, get_db, transaction
from app.core.errors import AppError, NotFound

router = APIRouter(prefix="/investigations", tags=["investigations"])


class InvestigationCreate(BaseModel):
    dataset_id: str = Field(min_length=1, max_length=120)
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(default="", max_length=2000)
    severity: Literal["low", "medium", "high", "critical"] = "high"
    downtime_start: Optional[datetime] = None
    candidate_causes: list[str] = Field(min_length=1, max_length=12)

    @field_validator("candidate_causes")
    @classmethod
    def clean_candidate_causes(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values if value.strip()]
        if not cleaned:
            raise ValueError("Provide at least one candidate cause.")
        if any(len(value) > 200 for value in cleaned):
            raise ValueError("Candidate causes must be 200 characters or fewer.")
        if len({value.casefold() for value in cleaned}) != len(cleaned):
            raise ValueError("Candidate causes must be unique.")
        return cleaned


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


@router.post("", response_model=CaseDetail, status_code=status.HTTP_201_CREATED, summary="Create an investigation from an uploaded dataset")
async def create_case(req: InvestigationCreate):
    db = get_db()
    dataset = await db[Col.DATASETS].find_one({"id": req.dataset_id})
    if not dataset:
        raise NotFound("dataset", req.dataset_id)
    if dataset.get("origin") != "uploaded":
        raise AppError(422, "dataset_not_uploaded", "Investigations can be created from uploaded datasets.")
    asset_id = dataset.get("asset_id")
    if not asset_id:
        raise AppError(422, "dataset_asset_required", "Link the uploaded dataset to an asset before creating an investigation.")
    asset = Asset.from_mongo(await db[Col.ASSETS].find_one({"id": asset_id}))
    if not asset:
        raise NotFound("asset", asset_id)

    now = datetime.now(timezone.utc)
    case_id = f"INV-{now.year}-{uuid.uuid4().hex[:8].upper()}"
    summary = req.summary.strip() or f"Investigation created from uploaded dataset {req.dataset_id}."
    timeline = [TimelineEvent(at=now, kind="case", label="Investigation created")]
    if req.downtime_start:
        timeline.append(TimelineEvent(at=req.downtime_start, kind="trip", label="Reported trip"))
    case = InvestigationCase(
        id=case_id,
        title=req.title.strip(),
        asset_id=asset_id,
        status="open",
        severity=req.severity,
        opened_at=now,
        downtime_start=req.downtime_start,
        summary=summary,
        owner="Analyst",
        dataset_id=req.dataset_id,
        timeline=timeline,
        synthetic=False,
        provenance=Provenance(
            source=f"uploaded_dataset:{req.dataset_id}",
            generator="user_input",
            generated_at=now,
            notes="Investigation metadata and candidate causes were entered by the user.",
        ),
    )
    hypotheses = [
        Hypothesis(
            id=f"HYP-{uuid.uuid4().hex[:8].upper()}",
            case_id=case_id,
            title=title,
            component="User-specified",
            mechanism="User-supplied candidate; not independently verified.",
            prior_score=0.5,
            score_basis="user_supplied",
            synthetic=False,
        )
        for title in req.candidate_causes
    ]
    async with transaction(db):
        await db[Col.CASES].insert_one(case.to_mongo())
        for hypothesis in hypotheses:
            await db[Col.HYPOTHESES].insert_one(hypothesis.to_mongo())
    return CaseDetail(case=case, asset=asset, hypotheses=hypotheses, evidence=[], anomalies=[], maintenance=[])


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
