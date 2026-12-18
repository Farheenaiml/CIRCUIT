"""Incident Replay: assemble a chronological, time-scrubbable view of a case.

Every item carries an `available_at` time (when it would have been known during the incident) so the
client scrubber can reveal only what existed by the playhead. Post-trip inspection findings and later
evidence are gated behind their own availability time and never leaked earlier. No historical ranking
snapshots are stored, so any ranking shown elsewhere is labelled a RETROSPECTIVE RECOMPUTATION.
"""
import hashlib
import json
from dataclasses import replace
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Query
from starlette.concurrency import run_in_threadpool

from app.analytics.preprocessing import load_version_frame
from app.contracts.data import DatasetVersion
from app.contracts.rca import RcaAnalysis, RcaRequest
from app.contracts.replay import (
    ReplayBundle, ReplayChannel, ReplayEvidence, ReplayEvent, ReplayInterval, ReplaySensors, ReplaySnapshot,
)
from app.core.config import settings
from app.core.db import Col, get_db
from app.core.errors import AppError, NotFound
from app.core.workspace import workspace_storage_dir
from app.services.investigations import get_case_or_404
from app.services.rca import _docs, _retrieval_context, gather_inputs, score_inputs

router = APIRouter(prefix="/replay", tags=["incident replay"])

DISCLAIMER = ("CIRCUIT stored no ranking snapshots during this incident. Any hypothesis ranking is a "
              "RETROSPECTIVE RECOMPUTATION over the evidence available by the chosen time, not a prediction "
              "the system made as the event unfolded.")


def _iso(v) -> Optional[str]:
    if v is None:
        return None
    ts = pd.Timestamp(v)
    ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
    return ts.isoformat()


def evidence_available_at(ev: dict) -> Optional[str]:
    """When this evidence would first have been knowable. Static specs are always available (None)."""
    kind = ev.get("kind")
    if kind == "spec_reference":
        return None
    if kind == "sensor_anomaly":
        return _iso(ev.get("observed_end") or ev.get("observed_start") or ev.get("recorded_at"))
    # maintenance / inspection / alarm / operator: known at the moment it was observed/performed
    return _iso(ev.get("observed_start") or ev.get("observed_end") or ev.get("recorded_at"))


async def _bundle(case_id: str) -> ReplayBundle:
    db = get_db()
    case = await get_case_or_404(case_id)
    asset = await db[Col.ASSETS].find_one({"id": case.asset_id}, {"_id": 0}) or {}
    names = {s["key"]: s["name"] for s in asset.get("sensors", [])}
    units = {s["key"]: s["unit"] for s in asset.get("sensors", [])}
    latest_analysis = await db[Col.RCA].find_one({"case_id": case_id}, sort=[("created_at", -1)])
    selected_run = None
    if latest_analysis and latest_analysis.get("run_id"):
        selected_run = await db[Col.RUNS].find_one({"id": latest_analysis["run_id"]}, {"_id": 0})
    if selected_run is None:
        selected_run = await db[Col.RUNS].find_one({"case_id": case_id}, {"_id": 0}, sort=[("created_at", -1)])
    dataset_version_id = (latest_analysis or {}).get("dataset_version_id") or (selected_run or {}).get("dataset_version_id")
    dataset_version = await db[Col.VERSIONS].find_one({"id": dataset_version_id}, {"_id": 0}) if dataset_version_id else None
    if dataset_version is None and case.dataset_id:
        dataset = await db[Col.DATASETS].find_one({"id": case.dataset_id}, {"_id": 0})
        if dataset:
            dataset_version = await db[Col.VERSIONS].find_one(
                {"dataset_id": case.dataset_id, "version": dataset["current_version"]}, {"_id": 0}
            )
            dataset_version_id = dataset_version.get("id") if dataset_version else None
    trip = _iso((selected_run or {}).get("trip_at") or case.downtime_start)

    # Read the exact selected dataset version; never merge series from other cases or versions.
    timestamps: list[str] = []
    channels: list[ReplayChannel] = []
    step = 1
    if dataset_version:
        version = DatasetVersion.from_mongo(dataset_version)
        frame, _ = await run_in_threadpool(load_version_frame, workspace_storage_dir(), version.file_path, 1)
        n = len(frame)
        step = max(1, -(-n // 450))
        sampled = frame.iloc[::step]
        timestamps = [_iso(t) for t in sampled.index]
        for key in sampled.columns:
            values = [None if pd.isna(value) else float(value) for value in sampled[key]]
            channels.append(ReplayChannel(sensor_key=str(key), name=names.get(str(key), str(key)),
                                          unit=units.get(str(key), ""), values=values))
    else:
        series_docs = await db[Col.SERIES].find(
            {"asset_id": case.asset_id, "dataset_id": case.dataset_id}, {"_id": 0}
        ).to_list(50)
        if series_docs:
            n = len(series_docs[0]["timestamps"])
            step = max(1, -(-n // 450))
            timestamps = [_iso(t) for t in series_docs[0]["timestamps"][::step]]
            for d in series_docs:
                channels.append(ReplayChannel(sensor_key=d["sensor_key"], name=names.get(d["sensor_key"], d["sensor_key"]),
                                              unit=d.get("unit") or units.get(d["sensor_key"], ""), values=d["values"][::step]))

    # Prefer the exact detector run used by the latest analysis; otherwise use this case's latest run.
    if selected_run:
        iv_docs = await db[Col.ANOMALIES].find(
            {"run_id": selected_run["id"]}, {"_id": 0}
        ).sort("start", 1).to_list(500)
    else:
        iv_docs = await db[Col.ANOMALIES].find(
            {"case_id": case_id, "method": "seeded_label"}, {"_id": 0}
        ).sort("start", 1).to_list(500)
    intervals = [ReplayInterval(id=i["id"], sensor_key=i.get("sensor_key", ""), start=_iso(i["start"]), end=_iso(i["end"]),
                                label=i.get("label", "abnormal"), severity=i.get("severity", "medium"),
                                description=i.get("description", "")) for i in iv_docs]

    # Evidence with availability gating
    ev_docs = await db[Col.EVIDENCE].find({"case_id": case_id}, {"_id": 0}).sort("evidence_id", 1).to_list(1000)
    evidence = []
    for e in ev_docs:
        avail = evidence_available_at(e)
        future_only = bool(trip and avail and avail > trip)
        src = e.get("source") or {}
        evidence.append(ReplayEvidence(
            evidence_id=e["evidence_id"], title=e.get("title", ""), kind=e.get("kind", ""), summary=e.get("summary", ""),
            polarity=e.get("polarity", "neutral"), available_at=avail, observed_start=_iso(e.get("observed_start")),
            observed_end=_iso(e.get("observed_end")), source_type=src.get("source_type"), source_id=src.get("source_id"),
            content_hash=e.get("content_hash"), future_only=future_only))

    # Chronological event rail: case timeline + maintenance + anomaly onsets
    events: list[ReplayEvent] = []
    for t in case.timeline:
        at = _iso(t.at)
        events.append(ReplayEvent(at=at, available_at=at, kind=t.kind, category="timeline", label=t.label, ref_id=t.ref_id))
    for m in await db[Col.MAINTENANCE].find({"asset_id": case.asset_id}, {"_id": 0}).sort("performed_at", 1).to_list(500):
        if m.get("case_id") and m["case_id"] != case_id:
            continue
        if m.get("dataset_version_id") and dataset_version_id and m["dataset_version_id"] != dataset_version_id:
            continue
        at = _iso(m.get("performed_at"))
        events.append(ReplayEvent(at=at, available_at=at, kind=m.get("event_type", "maintenance"), category="maintenance",
                                  label=f"{m.get('event_type', 'work').title()}: {m.get('description', '')[:80]}", ref_id=m.get("id")))
    events = [e for e in events if e.at]
    events.sort(key=lambda e: e.at)

    return ReplayBundle(
        case_id=case_id, dataset_id=case.dataset_id, dataset_version_id=dataset_version_id,
        window_start=timestamps[0] if timestamps else None, window_end=timestamps[-1] if timestamps else None,
        trip_at=trip, sensors=ReplaySensors(timestamps=timestamps, downsample_step=step, channels=channels),
        intervals=intervals, events=events, evidence=evidence, has_historical_snapshots=False, ranking_disclaimer=DISCLAIMER)


@router.get("/{case_id}", response_model=ReplayBundle, summary="Full replay bundle for a case")
async def get_replay(case_id: str):
    return await _bundle(case_id)


@router.get("/{case_id}/at", response_model=ReplaySnapshot, summary="Authoritative visibility snapshot at a replay time")
async def replay_at(case_id: str, t: str = Query(..., description="ISO timestamp of the playhead")):
    bundle = await _bundle(case_id)
    try:
        ts = pd.Timestamp(t)
    except (ValueError, TypeError):
        raise AppError(422, "invalid_timestamp", f"'{t}' is not a valid ISO timestamp")
    if ts is pd.NaT or pd.isna(ts):
        raise AppError(422, "invalid_timestamp", f"'{t}' is not a valid ISO timestamp")
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")

    def le(x: Optional[str]) -> bool:
        if x is None:
            return False
        xt = pd.Timestamp(x)
        if xt.tzinfo is None:
            xt = xt.tz_localize("UTC")
        return xt <= ts

    cutoff = 0
    for i, stamp in enumerate(bundle.sensors.timestamps):
        xt = pd.Timestamp(stamp)
        if xt.tzinfo is None:
            xt = xt.tz_localize("UTC")
        if xt <= ts:
            cutoff = i + 1
        else:
            break
    # spec references (available_at None) are static and always visible
    visible_ev = [e.evidence_id for e in bundle.evidence if e.available_at is None or le(e.available_at)]
    hidden_ev = [e.evidence_id for e in bundle.evidence if e.available_at is not None and not le(e.available_at)]
    return ReplaySnapshot(
        case_id=case_id, t=_iso(ts), sensor_cutoff_index=cutoff,
        visible_interval_ids=[iv.id for iv in bundle.intervals if le(iv.start)],
        visible_event_count=sum(1 for e in bundle.events if le(e.available_at)),
        visible_evidence_ids=visible_ev, hidden_future_evidence_ids=hidden_ev)


@router.get("/{case_id}/rca", response_model=RcaAnalysis, summary="Recompute a retrospective ranking using only information available at a replay time")
async def replay_rca(
    case_id: str,
    t: str = Query(..., description="ISO timestamp of the replay playhead"),
    analysis_id: Optional[str] = Query(None, description="Optional analysis to pin its detector run and dataset version"),
):
    case = await get_case_or_404(case_id)
    if analysis_id:
        stored = RcaAnalysis.from_mongo(await get_db()[Col.RCA].find_one({"id": analysis_id}))
        if not stored:
            raise NotFound("rca_analysis", analysis_id)
        if stored.case_id != case_id:
            raise AppError(422, "analysis_case_mismatch", f"Analysis {analysis_id} does not belong to case {case_id}.")
        request = RcaRequest(case_id=case_id, run_id=stored.run_id, dataset_version_id=stored.dataset_version_id,
                             use_seeded_labels=stored.anomaly_source == "seeded_label")
    else:
        stored = None
        request = RcaRequest(case_id=case_id)
    inp = await gather_inputs(request)
    try:
        cutoff = pd.Timestamp(t)
    except (ValueError, TypeError):
        raise AppError(422, "invalid_timestamp", f"'{t}' is not a valid ISO timestamp")
    if pd.isna(cutoff):
        raise AppError(422, "invalid_timestamp", f"'{t}' is not a valid ISO timestamp")
    cutoff = cutoff.tz_localize("UTC") if cutoff.tzinfo is None else cutoff.tz_convert("UTC")

    frame = inp["ctx"].frame.loc[lambda data: data.index <= cutoff]
    original_ctx = inp["ctx"]
    visible_meta = {}
    for ref_id, meta in original_ctx.interval_meta.items():
        if meta["start"] <= cutoff:
            visible_meta[ref_id] = {**meta, "end": min(meta["end"], cutoff)}
    flagged = {
        sensor: [ref_id for ref_id in ids if ref_id in visible_meta]
        for sensor, ids in original_ctx.flagged.items()
    }
    window = original_ctx.window
    if window is None or window[0] > cutoff:
        window = None
    else:
        window = (window[0], min(window[1], cutoff))
    baseline = (original_ctx.baseline[0], min(original_ctx.baseline[1], cutoff))
    ctx = replace(original_ctx, frame=frame, baseline=baseline, window=window, flagged=flagged, interval_meta=visible_meta)

    docs = await _docs(case.id, inp["asset_id"], inp["ds"].id, inp["version"].id, cutoff)
    docs, retrieval_metrics = await _retrieval_context(docs, inp["hyps"], inp["version"].id, cutoff)
    historical_input = {**inp, "ctx": ctx, "docs": docs, "ref": cutoff, "ref_basis": "replay_playhead",
                        "retrieval_metrics": retrieval_metrics}
    result = await run_in_threadpool(score_inputs, historical_input)
    cited = sorted({f"{c['ref_id']}|{c.get('content_hash')}" for h in result["hypotheses"] for c in h["citations"]})
    fingerprint = hashlib.sha256(json.dumps([inp["source"]["hash"], cutoff.isoformat(), cited]).encode()).hexdigest()
    warnings = list(inp["warnings"]) + list(retrieval_metrics.get("warnings", []))
    if len(frame) < 5:
        warnings.append("Too few sensor rows were available by this replay time for a reliable baseline.")
    if stored:
        warnings.append("This is a new retrospective recomputation, not the ranking originally stored in the selected analysis.")
    else:
        warnings.append("This is a retrospective recomputation; CIRCUIT stored no historical ranking snapshot.")
    ranked = result["hypotheses"]
    status = "insufficient" if not ranked or all(h["confidence"] == "insufficient" for h in ranked) else \
        "limited" if inp["library"] or all(h["confidence"] in ("limited", "insufficient") for h in ranked) else "ranked"
    return RcaAnalysis(
        id=f"RCA-REPLAY-{fingerprint[:12].upper()}", case_id=case_id, run_id=inp["run"].id if inp["run"] else None,
        asset_id=inp["asset_id"], anomaly_source=inp["anomaly_source"], dataset_id=inp["ds"].id,
        dataset_version_id=inp["version"].id, input_origin=inp["ds"].origin, input_label=inp["ds"].origin.upper(),
        status=status, reference_time=cutoff, reference_basis="replay_playhead", hypotheses=ranked,
        summary=result["summary"], warnings=warnings, sensor_roles=result["roles"], weights=result["weights"],
        parameters={"retrospective": True, "cutoff": cutoff.isoformat(), "penalty_weight": result["penalty_weight"]},
        retrieval_method=f"{retrieval_metrics['method']} (time-filtered retrospective corpus)",
        retrieval_mode=retrieval_metrics["method"],
        retrieval_metrics=retrieval_metrics, input_fingerprint=fingerprint, computed=True, created_at=pd.Timestamp.now(tz="UTC").to_pydatetime(),
    )
