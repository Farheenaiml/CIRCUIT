"""Anomaly boundary: seeded interval labels (Phase 1) and real detector runs (Phase 2)."""
import uuid
from datetime import datetime, timezone
from time import perf_counter_ns
from typing import Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Query
from starlette.concurrency import run_in_threadpool

from app.analytics.detectors import detect
from app.analytics.preprocessing import load_version_frame
from app.contracts.common import Page
from app.contracts.data import DatasetVersion, SensorDataset
from app.contracts.detection import DetectionRequest, DetectionRun, DetectionRunDetail, ScoreSeries
from app.contracts.evidence import AnomalyInterval
from app.core.config import settings
from app.core.db import Col, get_db, transaction
from app.core.errors import NotFound
from app.core.workspace import workspace_storage_dir

router = APIRouter(prefix="/anomaly", tags=["anomaly"])


@router.get("/intervals", response_model=Page[AnomalyInterval], summary="List labelled anomaly intervals")
async def list_intervals(case_id: Optional[str] = None, asset_id: Optional[str] = None, label: Optional[str] = None,
                         run_id: Optional[str] = None, method: Optional[str] = None, limit: int = 100):
    q: dict = {}
    if run_id:
        q["run_id"] = run_id
    if method:
        q["method"] = method
    if case_id:
        q["case_id"] = case_id
    if asset_id:
        q["asset_id"] = asset_id
    if label:
        q["label"] = label
    items = [AnomalyInterval.from_mongo(d) for d in await get_db()[Col.ANOMALIES].find(q).sort("start", -1).to_list(limit)]
    return Page[AnomalyInterval](items=items, total=len(items))


SEVERITY = {"robust_z": (6.0, 10.0), "isolation_forest": (1.2, 1.5)}


def _downsample(scores: dict, max_points: int) -> ScoreSeries:
    n = len(scores["timestamps"])
    step = max(1, -(-n // max_points))
    return ScoreSeries(timestamps=scores["timestamps"][::step], score=scores["score"][::step], state=scores["state"][::step], downsample_step=step)


async def _resolve_version(dataset_id: str, version: Optional[int]) -> tuple[SensorDataset, DatasetVersion]:
    db = get_db()
    ds = SensorDataset.from_mongo(await db[Col.DATASETS].find_one({"id": dataset_id}))
    if not ds:
        raise NotFound("dataset", dataset_id)
    v = DatasetVersion.from_mongo(await db[Col.VERSIONS].find_one({"dataset_id": dataset_id, "version": version or ds.current_version}))
    if not v:
        raise NotFound("dataset_version", f"{dataset_id} v{version}")
    return ds, v


async def _resolve_trip(req: DetectionRequest, ds: SensorDataset) -> tuple[Optional[datetime], str, Optional[str]]:
    if req.trip_at:
        return req.trip_at, "request", req.case_id
    q = {"id": req.case_id} if req.case_id else {"dataset_id": ds.id}
    case = await get_db()[Col.CASES].find_one(q)
    if case and case.get("downtime_start"):
        return datetime.fromisoformat(case["downtime_start"].replace("Z", "+00:00")), "case", case["id"]
    return None, "none", req.case_id


@router.post("/runs", response_model=DetectionRunDetail, status_code=201, summary="Run a detector on a dataset version")
async def create_run(req: DetectionRequest):
    started_ns = perf_counter_ns()
    db = get_db()
    ds, version = await _resolve_version(req.dataset_id, req.version)
    trip_at, trip_source, case_id = await _resolve_trip(req, ds)
    preprocessing_started_ns = perf_counter_ns()
    frame, lineage = await run_in_threadpool(load_version_frame, workspace_storage_dir(), version.file_path, req.smoothing_window)
    preprocessing_ms = (perf_counter_ns() - preprocessing_started_ns) / 1_000_000
    trip_ts = pd.Timestamp(trip_at).tz_convert("UTC") if trip_at else None
    detection_started_ns = perf_counter_ns()
    res = await run_in_threadpool(detect, frame, req.detector, req.threshold, req.baseline_fraction, trip_ts)
    detection_ms = (perf_counter_ns() - detection_started_ns) / 1_000_000
    times = frame.index.to_pydatetime()
    if trip_source == "none" and res.trip_idx is not None:
        trip_at, trip_source = times[res.trip_idx], "detected_shutdown"

    run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
    lo, hi = SEVERITY[req.detector]
    norm = 1.0 if req.detector == "robust_z" else res.threshold
    intervals: list[AnomalyInterval] = []
    for k, iv in enumerate(res.intervals, start=1):
        start, end = times[iv.start_idx], times[iv.end_idx]
        phase = "no_trip_reference" if trip_at is None else ("pre_trip" if start < trip_at else "post_trip")
        npts = iv.end_idx - iv.start_idx + 1
        if iv.kind == "shutdown":
            intervals.append(AnomalyInterval(
                id=f"{run_id}-S{k:02d}", case_id=case_id, asset_id=ds.asset_id or "", sensor_key="*", start=start, end=end, label="shutdown",
                severity="low", description=f"Machine shutdown / idle state ({npts} points). Excluded from fault scoring — not classified as a fault.",
                method="detector", detector=req.detector, run_id=run_id, dataset_version_id=version.id, phase=phase, n_points=npts, synthetic=False))
            continue
        ratio = iv.peak / norm
        sev = "high" if ratio > hi else "medium" if ratio > lo else "low"
        lead = next(iter(iv.contributions), "—")
        intervals.append(AnomalyInterval(
            id=f"{run_id}-A{k:02d}", case_id=case_id, asset_id=ds.asset_id or "", sensor_key=lead, start=start, end=end, label="abnormal",
            severity=sev, description=f"{npts} points above threshold; peak score {iv.peak:.2f}; led by {lead} ({iv.contributions.get(lead, 0):.0%}).",
            method="detector", detector=req.detector, score=round(iv.peak, 4), run_id=run_id, dataset_version_id=version.id, phase=phase,
            affected_sensors=iv.affected, contributions=iv.contributions, n_points=npts, synthetic=False))

    b0, b1 = res.baseline_slice
    run = DetectionRun(
        id=run_id, dataset_id=ds.id, dataset_version_id=version.id, dataset_version=version.version, input_sha256=version.sha256,
        asset_id=ds.asset_id, case_id=case_id, detector=req.detector,
        params={"threshold": req.threshold, "baseline_fraction": req.baseline_fraction, "smoothing_window": req.smoothing_window},
        threshold=round(res.threshold, 6), threshold_basis=res.threshold_basis, status="complete", n_rows=len(frame),
        n_operating_rows=int((res.state != "shutdown").sum()), n_shutdown_rows=int((res.state == "shutdown").sum()),
        baseline_start=times[b0], baseline_end=times[b1], baseline_rows=int((res.state == "baseline").sum()),
        trip_at=trip_at, trip_source=trip_source, sensors_analysed=res.analysed, sensors_skipped=res.skipped, baselines=res.baselines,
        contributions=res.contributions, fault_interval_count=sum(i.label == "abnormal" for i in intervals),
        shutdown_interval_count=sum(i.label == "shutdown" for i in intervals), flagged_points=res.flagged_points,
        lineage=lineage, warnings=res.warnings, input_origin=ds.origin,
        execution_metrics={
            "preprocessing_ms": round(preprocessing_ms, 3),
            "detection_ms": round(detection_ms, 3),
            "total_ms": round((perf_counter_ns() - started_ns) / 1_000_000, 3),
        },
        created_at=datetime.now(timezone.utc))
    scores = {"run_id": run_id, "timestamps": [t.isoformat() for t in times],
              "score": [None if np.isnan(v) else round(float(v), 5) for v in res.score], "state": [str(s) for s in res.state]}
    async with transaction(db):
        await db[Col.RUN_SCORES].insert_one(dict(scores))
        if intervals:
            await db[Col.ANOMALIES].insert_many([i.to_mongo() for i in intervals])
        await db[Col.RUNS].insert_one(run.to_mongo())
    return DetectionRunDetail(run=run, intervals=intervals, scores=_downsample(scores, 1500))


async def _with_origin(run: DetectionRun) -> DetectionRun:
    if run.input_origin is None:
        ds = await get_db()[Col.DATASETS].find_one({"id": run.dataset_id}, {"origin": 1})
        run.input_origin = ds.get("origin") if ds else None
    return run


@router.get("/runs", response_model=Page[DetectionRun], summary="List detector runs")
async def list_runs(dataset_id: Optional[str] = None, case_id: Optional[str] = None, limit: int = Query(20, le=200)):
    q: dict = {}
    if dataset_id:
        q["dataset_id"] = dataset_id
    if case_id:
        q["case_id"] = case_id
    items = [await _with_origin(DetectionRun.from_mongo(d)) for d in await get_db()[Col.RUNS].find(q).sort("created_at", -1).to_list(limit)]
    return Page[DetectionRun](items=items, total=len(items))


@router.get("/runs/{run_id}", response_model=DetectionRunDetail, summary="Detector run with intervals and score series")
async def get_run(run_id: str, max_points: int = Query(1500, ge=50, le=20000)):
    db = get_db()
    run = DetectionRun.from_mongo(await db[Col.RUNS].find_one({"id": run_id}))
    if not run:
        raise NotFound("run", run_id)
    run = await _with_origin(run)
    intervals = [AnomalyInterval.from_mongo(d) for d in await db[Col.ANOMALIES].find({"run_id": run_id}).sort("start", 1).to_list(1000)]
    scores = await db[Col.RUN_SCORES].find_one({"run_id": run_id}) or {"timestamps": [], "score": [], "state": []}
    return DetectionRunDetail(run=run, intervals=intervals, scores=_downsample(scores, max_points))

