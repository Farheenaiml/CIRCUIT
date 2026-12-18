"""RCA scoring boundary (Phase 3): TF-IDF evidence retrieval + deterministic hypothesis ranking."""
import hashlib
import json
import uuid
from dataclasses import replace
from datetime import datetime, timezone
from functools import lru_cache
from time import perf_counter_ns
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Query
from starlette.concurrency import run_in_threadpool

from app.analytics import hybrid_rag, rca
from app.analytics.preprocessing import load_version_frame
from app.contracts.assets import MaintenanceEvent
from app.contracts.common import Page
from app.contracts.data import DatasetVersion, SensorDataset
from app.contracts.detection import DetectionRun
from app.contracts.evidence import AnomalyInterval, EvidenceItem
from app.contracts.investigation import Hypothesis
from app.contracts.rca import RcaAnalysis, RcaRequest, ResolvedRecord, RetrievalHit, RetrievalResponse
from app.core.config import settings
from app.core.db import Col, get_db
from app.core.errors import AppError, NotFound
from app.core.workspace import current_workspace_id
from app.services.investigations import get_case_or_404

router = APIRouter(prefix="/rca", tags=["rca scoring"])
INPUT_LABEL = {"synthetic_seed": "SYNTHETIC INPUT / COMPUTED ANALYSIS", "uploaded": "UPLOADED INPUT / COMPUTED ANALYSIS"}


@lru_cache(maxsize=8)
def _frame(workspace_id: Optional[str], file_path: str, smoothing: int) -> pd.DataFrame:
    root = settings.storage_dir if workspace_id is None else settings.storage_dir / "workspaces" / workspace_id
    return load_version_frame(root, file_path, smoothing)[0]


def record_hash(doc: dict) -> str:
    body = {k: v for k, v in doc.items() if k != "_id"}
    return "sha256:" + hashlib.sha256(json.dumps(body, sort_keys=True, default=str).encode()).hexdigest()


def _ts(v) -> Optional[pd.Timestamp]:
    return pd.Timestamp(v).tz_convert("UTC") if v is not None else None


async def _version(dataset_id: str, version_id: Optional[str] = None) -> tuple[SensorDataset, DatasetVersion]:
    db = get_db()
    ds = SensorDataset.from_mongo(await db[Col.DATASETS].find_one({"id": dataset_id}))
    if not ds:
        raise NotFound("dataset", dataset_id)
    query = {"dataset_id": ds.id, "id": version_id} if version_id else {"dataset_id": ds.id, "version": ds.current_version}
    version = DatasetVersion.from_mongo(await db[Col.VERSIONS].find_one(query))
    if not version:
        raise NotFound("dataset_version", version_id or f"{ds.id}-v{ds.current_version}")
    return ds, version


async def _docs(case_id: Optional[str], asset_id: Optional[str], dataset_id: Optional[str],
                dataset_version_id: Optional[str], cutoff: Optional[pd.Timestamp], db=None) -> list[rca.Doc]:
    db = db or get_db()
    docs: list[rca.Doc] = []
    if case_id:
        for e in [EvidenceItem.from_mongo(d) for d in await db[Col.EVIDENCE].find({"case_id": case_id}).sort("evidence_id", 1).to_list(1000)]:
            source_record = None
            dv = None
            if e.source.source_type == "sensor_series":
                if e.source.source_id != dataset_id:
                    continue
                v = await db[Col.VERSIONS].find_one({"id": dataset_version_id})
                dv = v["id"] if v else None
            elif e.source.source_type in ("maintenance_event", "inspection"):
                source_record = await db[Col.MAINTENANCE].find_one({"id": e.source.source_id})
                if not source_record or source_record.get("asset_id") != asset_id:
                    continue
                source_version = source_record.get("dataset_version_id")
                if source_version and source_version != dataset_version_id:
                    continue
            observed_at = _ts(e.observed_start) or (_ts(source_record.get("performed_at")) if source_record else None)
            if cutoff is not None and (observed_at is None or observed_at > cutoff):
                continue
            docs.append(rca.Doc(ref_type="evidence", ref_id=e.evidence_id, kind=e.kind, at=observed_at,
                                text=f"{e.title}. {e.summary}. {e.source.excerpt or ''} {e.kind.replace('_', ' ')}",
                                source_id=e.source.source_id, source_type=e.source.source_type, content_hash=e.content_hash,
                                dataset_version_id=dv, hyp_links={h: e.polarity for h in e.hypothesis_ids}))
    if asset_id:
        for raw in await db[Col.MAINTENANCE].find({"asset_id": asset_id}).sort("performed_at", 1).to_list(1000):
            m = MaintenanceEvent.from_mongo(raw)
            if m.case_id and m.case_id != case_id:
                continue
            if m.dataset_version_id and m.dataset_version_id != dataset_version_id:
                continue
            observed_at = _ts(m.performed_at)
            if cutoff is not None and (observed_at is None or observed_at > cutoff):
                continue
            docs.append(rca.Doc(ref_type="maintenance_event", ref_id=m.id, at=_ts(m.performed_at),
                                kind="inspection_finding" if m.event_type == "inspection" else "maintenance_record",
                                text=f"{m.event_type} {m.work_order}. {m.description} {' '.join(m.parts)}",
                                source_id=m.id, source_type="maintenance_event", content_hash=record_hash(raw),
                                dataset_version_id=m.dataset_version_id))
    return docs


async def _retrieval_context(docs: list[rca.Doc], hyps: list[dict], dataset_version_id: str,
                             ref: pd.Timestamp) -> tuple[list[rca.Doc], dict]:
    if not docs or not hyps:
        return docs, {"method": "none", "methods_used": [], "indexed_documents": len(docs), "latency_ms": 0.0,
                      "retrieved_ids": [], "warnings": []}
    selected: dict[str, set[str]] = {}
    methods: set[str] = set()
    warnings: set[str] = set()
    latency_ms = 0.0
    for hyp in hyps:
        mode = hyp.get("mode") or rca.mode_for(f"{hyp.get('title', '')} {hyp.get('component', '')}")
        query = f"{hyp.get('title', '')} {hyp.get('component', '')} {hyp.get('mechanism', '')} {mode['query'] if mode else ''}"
        result = await run_in_threadpool(
            hybrid_rag.retrieve, docs, query, dataset_version_id, ref, 20, "hybrid",
        )
        methods.add(result.method)
        latency_ms += result.latency_ms
        if result.warning:
            warnings.add(result.warning)
        for item in result.items:
            selected.setdefault(item["ref_id"], set()).add(hyp["id"])
    context = [
        replace(doc, retrieved_for_hypotheses=frozenset(selected[doc.ref_id]))
        for doc in docs if doc.ref_id in selected
    ]
    methods_used = sorted(methods)
    effective = next(iter(methods)) if len(methods) == 1 else "mixed"
    return context, {
        "method": effective,
        "methods_used": methods_used,
        "indexed_documents": len(docs),
        "retrieved_ids": [doc.ref_id for doc in context],
        "latency_ms": round(latency_ms, 3),
        "warnings": sorted(warnings),
    }


async def gather_inputs(req: RcaRequest) -> dict:
    db = get_db()
    case = await get_case_or_404(req.case_id) if req.case_id else None
    run = None
    if req.run_id:
        run = DetectionRun.from_mongo(await db[Col.RUNS].find_one({"id": req.run_id}))
        if not run:
            raise NotFound("run", req.run_id)
        if case and run.case_id != case.id and run.dataset_id != case.dataset_id:
            raise AppError(422, "run_case_mismatch", f"Run {run.id} does not belong to case {case.id}")
    elif case and not req.use_seeded_labels and not req.dataset_version_id:
        run = DetectionRun.from_mongo(await db[Col.RUNS].find_one({"case_id": case.id}, sort=[("created_at", -1)]))
    if not case and not run:
        raise AppError(422, "missing_input", "Provide case_id or run_id")

    warnings: list[str] = []
    asset_id = case.asset_id if case else run.asset_id
    if run:
        if req.dataset_version_id and run.dataset_version_id != req.dataset_version_id:
            raise AppError(422, "run_version_mismatch", f"Run {run.id} is not associated with dataset version {req.dataset_version_id}.")
        version = DatasetVersion.from_mongo(await db[Col.VERSIONS].find_one({"id": run.dataset_version_id}))
        ds = SensorDataset.from_mongo(await db[Col.DATASETS].find_one({"id": run.dataset_id}))
        raw_iv = await db[Col.ANOMALIES].find({"run_id": run.id}).sort("start", 1).to_list(1000)
        baseline = (_ts(run.baseline_start), _ts(run.baseline_end))
        source = dict(ref_type="detection_run", ref_id=run.id, dataset_version_id=run.dataset_version_id, hash="sha256:" + run.input_sha256)
        trip = _ts(run.trip_at) or (_ts(case.downtime_start) if case else None)
        label_basis, anomaly_source = "detector_flag", "computed_detector"
    else:
        if not case.dataset_id:
            raise AppError(422, "no_dataset", f"Case {case.id} has no linked dataset")
        ds, version = await _version(case.dataset_id, req.dataset_version_id)
        raw_iv = await db[Col.ANOMALIES].find({"case_id": case.id, "method": "seeded_label"}).sort("start", 1).to_list(1000)
        baseline = None
        source = dict(ref_type="dataset_version", ref_id=version.id, dataset_version_id=version.id, hash="sha256:" + version.sha256)
        trip = _ts(case.downtime_start)
        label_basis, anomaly_source = "seeded_label", "seeded_label"
        warnings.append("Anomaly intervals are seeded labels (SYNTHETIC), not detector output. Run detection for computed intervals.")

    smoothing = int(run.params.get("smoothing_window") or 1) if run else 1
    frame = await run_in_threadpool(_frame, current_workspace_id(), version.file_path, smoothing)
    ivs = [(AnomalyInterval.from_mongo(d), record_hash(d)) for d in raw_iv]
    if baseline is None:
        normal = [iv for iv, _ in ivs if iv.label == "normal"]
        baseline = (_ts(normal[0].start), _ts(normal[0].end)) if normal else (frame.index[0], frame.index[int(len(frame) * 0.3)])
    faults = [(iv, hsh) for iv, hsh in ivs if iv.label == "abnormal" and iv.phase != "post_trip" and (trip is None or _ts(iv.start) < trip)]
    flagged: dict[str, list[str]] = {}
    meta: dict[str, dict] = {}
    for iv, hsh in faults:
        meta[iv.id] = dict(start=_ts(iv.start), end=_ts(iv.end), hash=hsh, dataset_version_id=iv.dataset_version_id or version.id)
        for s in (iv.affected_sensors if iv.method == "detector" else [iv.sensor_key]):
            flagged.setdefault(s, []).append(iv.id)
    window = None
    if faults:
        end = max(_ts(iv.end) for iv, _ in faults)
        window = (min(_ts(iv.start) for iv, _ in faults), min(end, trip) if trip is not None else end)
    else:
        warnings.append("No pre-trip fault intervals: sensor symptom rules could not be evaluated.")
    ref = trip if trip is not None else (window[1] if window else frame.index[-1])
    ref_basis = "trip" if trip is not None else ("last_fault_interval" if window else "dataset_end")
    ctx = rca.SensorCtx(frame=frame, baseline=baseline, window=window, flagged=flagged, interval_meta=meta, label_basis=label_basis, source=source)

    library = case is None
    if library:
        hyps = [dict(id=f"FM-{m['code'].upper()}", title=f"Signature consistent with {m['label'].lower()}", component=m["component"],
                     mechanism=m["mechanism"], mode=m) for m in rca.MODES]
        warnings.append("No candidate causes are recorded for this dataset. Findings are failure-mode signatures consistent with flagged sensors, not root causes.")
    else:
        hyps = [Hypothesis.from_mongo(d).model_dump() for d in await db[Col.HYPOTHESES].find({"case_id": case.id}).sort("id", 1).to_list(100)]
        if not hyps:
            warnings.append("No candidate causes are recorded for this case. CIRCUIT does not invent causes.")
    docs = await _docs(case.id if case else None, asset_id, ds.id, version.id, ref)
    docs, retrieval_metrics = await _retrieval_context(docs, hyps, version.id, ref)
    return dict(case=case, run=run, ds=ds, version=version, asset_id=asset_id, hyps=hyps, docs=docs, ctx=ctx, sensors=list(frame.columns),
                ref=ref, ref_basis=ref_basis, library=library, warnings=warnings, source=source, anomaly_source=anomaly_source,
                smoothing=smoothing, retrieval_metrics=retrieval_metrics)


def expand_excluded(docs: list, excluded: frozenset) -> frozenset:
    """Disabling a record also disables records derived from the same source (e.g. an evidence item and its work order)."""
    sources = {d.source_id for d in docs if d.ref_id in excluded and d.source_id} | set(excluded)
    return frozenset(excluded | {d.ref_id for d in docs if d.source_id in sources or d.ref_id in sources})


def score_inputs(inp: dict, weights: Optional[dict] = None, penalty_weight: Optional[float] = None, excluded: frozenset = frozenset()) -> dict:
    excluded = expand_excluded(inp["docs"], excluded)
    ctx = inp["ctx"]
    if excluded:
        flagged = {s: [i for i in ids if i not in excluded] for s, ids in ctx.flagged.items()}
        muted = frozenset(s for s, ids in ctx.flagged.items() if ids and not flagged[s])
        ctx = replace(ctx, flagged=flagged, muted=muted)
    return rca.rank(inp["hyps"], inp["docs"], ctx, inp["sensors"], inp["ref"], inp["library"], weights, penalty_weight, excluded)


async def _build(req: RcaRequest) -> RcaAnalysis:
    started_ns = perf_counter_ns()
    preparation_started_ns = started_ns
    inp = await gather_inputs(req)
    preparation_ms = (perf_counter_ns() - preparation_started_ns) / 1_000_000
    case, run, ds, version, hyps, library, source = inp["case"], inp["run"], inp["ds"], inp["version"], inp["hyps"], inp["library"], inp["source"]
    warnings, asset_id, ref, ref_basis, smoothing = list(inp["warnings"]), inp["asset_id"], inp["ref"], inp["ref_basis"], inp["smoothing"]
    anomaly_source = inp["anomaly_source"]
    warnings.extend(inp["retrieval_metrics"].get("warnings", []))
    rca_started_ns = perf_counter_ns()
    result = await run_in_threadpool(score_inputs, inp)
    rca_processing_ms = (perf_counter_ns() - rca_started_ns) / 1_000_000
    if not result["maintenance_available"]:
        warnings.append("No maintenance or inspection records available for this asset: every finding is limited confidence.")

    ranked = result["hypotheses"]
    status = "insufficient" if not ranked or all(r["confidence"] == "insufficient" for r in ranked) else \
        "limited" if library or all(r["confidence"] in ("limited", "insufficient") for r in ranked) else "ranked"
    cited = sorted({f"{c['ref_id']}|{c['content_hash']}" for r in ranked for c in r["citations"]})
    fp = hashlib.sha256(json.dumps([source["hash"], cited, [h["id"] for h in hyps]]).encode()).hexdigest()
    origin = ds.origin if ds else "uploaded"
    analysis = RcaAnalysis(
        id=f"RCA-{uuid.uuid4().hex[:8].upper()}", case_id=case.id if case else None, run_id=run.id if run else None, asset_id=asset_id,
        anomaly_source=anomaly_source, dataset_id=ds.id if ds else None, dataset_version_id=version.id, input_origin=origin,
        input_label=INPUT_LABEL.get(origin, "COMPUTED ANALYSIS"), status=status, reference_time=ref, reference_basis=ref_basis,
        hypotheses=ranked, summary=result["summary"], warnings=warnings, sensor_roles=result["roles"], weights=rca.WEIGHTS,
        parameters={**rca.PARAMS, "smoothing_window": smoothing, "penalty_weight": rca.PENALTY_WEIGHT, "contradiction_strength": rca.CONTRA_STRENGTH},
        retrieval_method=f"{inp['retrieval_metrics']['method']} (filtered corpus; TF-IDF fallback when semantic model is unavailable)",
        retrieval_mode=inp["retrieval_metrics"]["method"],
        retrieval_metrics=inp["retrieval_metrics"], input_fingerprint=fp,
        execution_metrics={
            "anomaly_detection_ms": (run.execution_metrics or {}).get("detection_ms") if run else None,
            "retrieval_ms": inp["retrieval_metrics"].get("latency_ms", 0.0),
            "rca_processing_ms": round(rca_processing_ms, 3),
            "input_preparation_ms": round(preparation_ms, 3),
            "total_ms": round((perf_counter_ns() - started_ns) / 1_000_000, 3),
            "total_includes_persistence": False,
        },
        created_at=datetime.now(timezone.utc))
    analysis.execution_metrics["total_ms"] = round((perf_counter_ns() - started_ns) / 1_000_000, 3)
    return analysis


@router.get("/method", summary="Documented scoring weights, parameters and engineering rules")
async def method():
    return {"weights": rca.WEIGHTS, "weight_docs": rca.WEIGHT_DOCS, "penalty_weight": rca.PENALTY_WEIGHT,
            "contradiction_strength": rca.CONTRA_STRENGTH, "parameters": rca.PARAMS,
            "formula": "final = (0.20*T + 0.30*S + 0.20*M + 0.30*R) * (1 - 0.6*C)",
            "failure_modes": [{k: m[k] for k in ("code", "label", "symptoms", "leads", "absent", "support_terms", "contradict_terms")} for m in rca.MODES],
            "caveat": "Scores rank how well stored evidence fits each hypothesis. Sensor flags and contributions are statistical association, not proof of causation."}


@router.post("/analyses", response_model=RcaAnalysis, status_code=201, summary="Rank hypotheses for a case or detector run")
async def create_analysis(req: RcaRequest):
    a = await _build(req)
    await get_db()[Col.RCA].insert_one(a.to_mongo())
    return a


@router.get("/analyses", response_model=Page[RcaAnalysis], summary="List RCA analyses")
async def list_analyses(case_id: Optional[str] = None, run_id: Optional[str] = None, limit: int = Query(20, le=100)):
    q = {k: v for k, v in (("case_id", case_id), ("run_id", run_id)) if v}
    items = [RcaAnalysis.from_mongo(d) for d in await get_db()[Col.RCA].find(q).sort("created_at", -1).to_list(limit)]
    return Page[RcaAnalysis](items=items, total=len(items))


@router.get("/analyses/{analysis_id}", response_model=RcaAnalysis, summary="RCA analysis detail")
async def get_analysis(analysis_id: str):
    a = RcaAnalysis.from_mongo(await get_db()[Col.RCA].find_one({"id": analysis_id}))
    if not a:
        raise NotFound("rca_analysis", analysis_id)
    return a


@router.get("/retrieve", response_model=RetrievalResponse, summary="Hybrid evidence retrieval for a case")
async def retrieve(case_id: str, q: str = Query(..., min_length=2), limit: int = Query(10, ge=1, le=50),
                   method: str = Query("hybrid", pattern="^(hybrid|tfidf|semantic)$")):
    case = await get_case_or_404(case_id)
    ref = _ts(case.downtime_start) or pd.Timestamp.now(tz="UTC")
    dataset, version = await _version(case.dataset_id) if case.dataset_id else (None, None)
    docs = await _docs(case.id, case.asset_id, dataset.id if dataset else None,
                       version.id if version else None, ref)
    result = await run_in_threadpool(hybrid_rag.retrieve, docs, q, version.id if version else None, ref, limit, method)
    return RetrievalResponse(items=[RetrievalHit(**h) for h in result.items], total=len(result.items), method=result.method,
                             methods_used=result.methods_used, indexed_documents=result.indexed_documents,
                             latency_ms=round(result.latency_ms, 3), warning=result.warning)


LOOKUP = [("evidence", Col.EVIDENCE, "evidence_id"), ("maintenance_event", Col.MAINTENANCE, "id"), ("anomaly_interval", Col.ANOMALIES, "id"),
          ("detection_run", Col.RUNS, "id"), ("dataset_version", Col.VERSIONS, "id")]


@router.get("/records/{ref_id}", response_model=ResolvedRecord, summary="Resolve a cited ID to its stored record")
async def resolve_record(ref_id: str):
    db = get_db()
    for ref_type, col, fld in LOOKUP:
        doc = await db[col].find_one({fld: ref_id})
        if doc:
            doc.pop("_id", None)
            stored = doc.get("content_hash") or (("sha256:" + doc["sha256"]) if "sha256" in doc else None) or (("sha256:" + doc["input_sha256"]) if "input_sha256" in doc else None)
            return ResolvedRecord(ref_id=ref_id, ref_type=ref_type, content_hash=stored or record_hash(doc), record=json.loads(json.dumps(doc, default=str)))
    raise NotFound("record", ref_id)
