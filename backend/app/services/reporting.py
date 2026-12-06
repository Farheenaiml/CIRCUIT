from fastapi import APIRouter

from app.contracts.common import Page
from app.contracts.investigation import InvestigationReport
from app.core.db import Col, get_db

router = APIRouter(prefix="/reports", tags=["reporting"])


@router.get("", response_model=Page[InvestigationReport], summary="List generated reports (generation arrives in Phase 8)")
async def list_reports():
    items = [InvestigationReport.from_mongo(d) for d in await get_db()[Col.REPORTS].find({}).sort("created_at", -1).to_list(200)]
    return Page[InvestigationReport](items=items, total=len(items))
