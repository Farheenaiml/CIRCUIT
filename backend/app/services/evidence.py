"""Evidence mapping boundary. Phase 1 serves seeded evidence; Phase 4 adds automated mapping."""
from typing import Optional

from fastapi import APIRouter

from app.contracts.common import Page
from app.contracts.evidence import EvidenceItem, Polarity
from app.core.db import Col, get_db
from app.core.errors import NotFound

router = APIRouter(prefix="/evidence", tags=["evidence mapping"])


@router.get("", response_model=Page[EvidenceItem], summary="List evidence items")
async def list_evidence(case_id: Optional[str] = None, hypothesis_id: Optional[str] = None, polarity: Optional[Polarity] = None):
    q: dict = {}
    if case_id:
        q["case_id"] = case_id
    if hypothesis_id:
        q["hypothesis_ids"] = hypothesis_id
    if polarity:
        q["polarity"] = polarity
    items = [EvidenceItem.from_mongo(d) for d in await get_db()[Col.EVIDENCE].find(q).sort("evidence_id", 1).to_list(1000)]
    return Page[EvidenceItem](items=items, total=len(items))


@router.get("/{evidence_id}", response_model=EvidenceItem, summary="Evidence item detail")
async def get_evidence(evidence_id: str):
    item = EvidenceItem.from_mongo(await get_db()[Col.EVIDENCE].find_one({"evidence_id": evidence_id}))
    if not item:
        raise NotFound("evidence", evidence_id)
    return item
