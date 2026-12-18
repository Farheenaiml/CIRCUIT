"""Stored, citation-checked JSON investigation exports."""
import json
import uuid
from datetime import datetime, timezone
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from app.contracts.common import Page
from app.contracts.investigation import InvestigationReport
from app.core.config import settings
from app.core.db import Col, get_db
from app.core.errors import AppError, NotFound
from app.core.workspace import workspace_storage_dir
from app.services.investigations import get_case_or_404
from app.services.ledger import _chain_state, _verify
from app.services.pdf_report import render_investigation_pdf
from app.services.rca import LOOKUP, record_hash

router = APIRouter(prefix="/reports", tags=["reporting"])

LOOKUP_BY_TYPE = {ref_type: (collection, field) for ref_type, collection, field in LOOKUP}
SECTIONS = [
    "investigation",
    "dataset_and_version",
    "detector_run",
    "root_cause_analysis",
    "evidence_and_citations",
    "ledger_verification",
    "reviews_and_scenarios",
]


class ReportRequest(BaseModel):
    case_id: str


def _record_hash(ref_type: str, record: dict) -> str | None:
    if record.get("content_hash"):
        return record["content_hash"]
    if record.get("input_sha256"):
        return f"sha256:{record['input_sha256']}"
    if record.get("sha256"):
        return f"sha256:{record['sha256']}"
    if ref_type in {"maintenance_event", "anomaly_interval"}:
        return record_hash(record)
    return None


@router.get("", response_model=Page[InvestigationReport], summary="List generated investigation reports")
async def list_reports():
    items = [InvestigationReport.from_mongo(d) for d in await get_db()[Col.REPORTS].find({}).sort("created_at", -1).to_list(200)]
    return Page[InvestigationReport](items=items, total=len(items))


@router.post("", response_model=InvestigationReport, status_code=201, summary="Generate and store a verified JSON investigation report")
async def generate_report(req: ReportRequest):
    db = get_db()
    case = await get_case_or_404(req.case_id)
    analysis_docs = await db[Col.RCA].find({"case_id": case.id}, {"_id": 0}).sort("created_at", -1).to_list(1)
    if not analysis_docs:
        raise AppError(409, "report_requires_analysis", "Run deterministic RCA for this investigation before exporting a report.")
    analysis = analysis_docs[0]
    run = await db[Col.RUNS].find_one({"id": analysis.get("run_id")}, {"_id": 0}) if analysis.get("run_id") else None
    dataset = await db[Col.DATASETS].find_one({"id": analysis.get("dataset_id") or case.dataset_id}, {"_id": 0}) if (analysis.get("dataset_id") or case.dataset_id) else None
    version_id = analysis.get("dataset_version_id")
    version = await db[Col.VERSIONS].find_one({"id": version_id}, {"_id": 0}) if version_id else None
    if version is None and dataset:
        version = await db[Col.VERSIONS].find_one(
            {"dataset_id": dataset["id"], "version": dataset["current_version"]}, {"_id": 0}
        )

    citations = {}
    for hypothesis in analysis.get("hypotheses", []):
        for citation in hypothesis.get("citations", []):
            citations.setdefault(citation["ref_id"], citation)
    resolved = {}
    unresolved = []
    hash_mismatches = []
    for ref_id, citation in sorted(citations.items()):
        ref_type = citation["ref_type"]
        collection, field = LOOKUP_BY_TYPE[ref_type]
        record = await db[collection].find_one({field: ref_id}, {"_id": 0})
        if record is None:
            unresolved.append(ref_id)
            continue
        current_hash = _record_hash(ref_type, record)
        expected_hash = citation.get("content_hash")
        if expected_hash and current_hash and expected_hash != current_hash:
            hash_mismatches.append(ref_id)
        resolved[ref_id] = {
            "ref_type": ref_type,
            "content_hash": current_hash,
            "citation_hash": expected_hash,
            "record": record,
        }

    ledger_entries, sealed_at = await _verify(case.id)
    ledger_state = _chain_state(ledger_entries)
    evidence_docs = await db[Col.EVIDENCE].find({"case_id": case.id}, {"_id": 0}).sort("evidence_id", 1).to_list(1000)
    sealed_ids = {entry.evidence_id for entry in ledger_entries}
    unsealed_ids = sorted(record["evidence_id"] for record in evidence_docs if record["evidence_id"] not in sealed_ids)
    citation_validation_failed = bool(unresolved or hash_mismatches)
    if ledger_state == "MISMATCH" or citation_validation_failed:
        verification_status: Literal["verified", "unverified", "failed"] = "failed"
    elif ledger_state == "VERIFIED" and not unsealed_ids:
        verification_status = "verified"
    else:
        verification_status = "unverified"

    verification = {
        "status": verification_status,
        "ledger_state": ledger_state,
        "ledger_entry_count": len(ledger_entries),
        "ledger_sealed_at": sealed_at,
        "unsealed_evidence_ids": unsealed_ids,
        "citation_count": len(citations),
        "unresolved_citation_ids": unresolved,
        "citation_hash_mismatches": hash_mismatches,
        "limitation": "A verified hash chain establishes stored-record integrity since sealing, not real-world source authenticity.",
    }
    reviews = await db[Col.REVIEWS].find({"analysis_id": analysis["id"]}, {"_id": 0}).sort("created_at", -1).to_list(100)
    scenarios = await db[Col.SCENARIOS].find({"analysis_id": analysis["id"], "archived_at": None}, {"_id": 0}).sort("created_at", -1).to_list(100)
    limitations = [
        "This JSON export is an auditable snapshot; it is not an independent certification of source authenticity.",
        "Rank-stability trial outputs are not persisted by the current API and are not included.",
        "A final status is assigned only when every citation resolves and the case evidence ledger is complete and verified.",
    ]
    payload = {
        "schema_version": "circuit.investigation-report.v1",
        "report_id": f"RPT-{uuid.uuid4().hex[:12].upper()}",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "final" if verification_status == "verified" else "draft",
        "verification": verification,
        "sections": SECTIONS,
        "investigation": case.model_dump(mode="json"),
        "dataset": dataset,
        "dataset_version": version,
        "detector_run": run,
        "root_cause_analysis": analysis,
        "evidence": evidence_docs,
        "resolved_citations": resolved,
        "reviews": reviews,
        "counterfactual_scenarios": scenarios,
        "retrieval_method": analysis.get("retrieval_method"),
        "limitations": limitations,
    }
    report_id = payload["report_id"]
    storage_root = workspace_storage_dir()
    report_dir = storage_root / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    output_path = report_dir / f"{report_id}.json"
    relative_path = output_path.relative_to(storage_root).as_posix()
    output_path.write_text(json.dumps(payload, sort_keys=True, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8")
    report = InvestigationReport(
        id=report_id,
        case_id=case.id,
        title=f"{case.title} — Investigation report",
        status=payload["status"],
        format="json",
        file_path=relative_path,
        sections=SECTIONS,
        verification_status=verification_status,
        verification_details=verification,
        created_at=datetime.now(timezone.utc),
    )
    try:
        await db[Col.REPORTS].insert_one(report.to_mongo())
    except Exception:
        output_path.unlink(missing_ok=True)
        raise
    return report


@router.get("/{report_id}/download", summary="Download a stored investigation report as JSON or PDF")
async def download_report(report_id: str, format: Literal["json", "pdf"] = Query("json")):
    record = await get_db()[Col.REPORTS].find_one({"id": report_id}, {"_id": 0})
    report = InvestigationReport.from_mongo(record)
    if not report:
        raise NotFound("report", report_id)
    if report.format != "json" or not report.file_path:
        raise AppError(409, "report_not_downloadable", "This report does not have a downloadable JSON file.")
    root = workspace_storage_dir().resolve()
    output_path = (root / report.file_path).resolve()
    if not output_path.is_relative_to(root):
        raise AppError(500, "invalid_report_path", "Stored report path is outside the configured report storage directory.")
    if not output_path.is_file():
        raise NotFound("report_file", report_id)
    if format == "pdf":
        try:
            payload = json.loads(output_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AppError(500, "invalid_report_file", "The stored report snapshot could not be read.") from exc
        filename = quote(f"{report.id}.pdf", safe="")
        return Response(
            content=render_investigation_pdf(payload),
            media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
        )
    return FileResponse(output_path, media_type="application/json", filename=f"{report.id}.json")
