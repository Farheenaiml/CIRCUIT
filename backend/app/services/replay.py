"""Incident Replay (Phase 5): assemble a chronological, time-scrubbable view of a case.

Every item carries an `available_at` time (when it would have been known during the incident) so the
client scrubber can reveal only what existed by the playhead. Post-trip inspection findings and later
evidence are gated behind their own availability time and never leaked earlier. No historical ranking
snapshots are stored, so any ranking shown elsewhere is labelled a RETROSPECTIVE RECOMPUTATION.
"""
from typing import Optional

import pandas as pd
from fastapi import APIRouter, Query

from app.contracts.replay import (
    ReplayBundle, ReplayChannel, ReplayEvidence, ReplayEvent, ReplayInterval, ReplaySensors, ReplaySnapshot,
)
from app.core.db import Col, get_db
from app.core.errors import AppError
from app.services.investigations import get_case_or_404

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
    trip = _iso(case.downtime_start)

    # Sensor series (downsampled ~450 points)
    series_docs = await db[Col.SERIES].find({"asset_id": case.asset_id}).to_list(50)
    timestamps: list[str] = []
    channels: list[ReplayChannel] = []
    step = 1
    if series_docs:
        n = len(series_docs[0]["timestamps"])
        step = max(1, -(-n // 450))
        timestamps = [_iso(t) for t in series_docs[0]["timestamps"][::step]]
        for d in series_docs:
            channels.append(ReplayChannel(sensor_key=d["sensor_key"], name=names.get(d["sensor_key"], d["sensor_key"]),
                                          unit=d.get("unit") or units.get(d["sensor_key"], ""), values=d["values"][::step]))

    # Anomaly intervals (seeded labels for this case)
    iv_docs = await db[Col.ANOMALIES].find({"case_id": case_id, "method": "seeded_label"}, {"_id": 0}).sort("start", 1).to_list(500)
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
        at = _iso(m.get("performed_at"))
        events.append(ReplayEvent(at=at, available_at=at, kind=m.get("event_type", "maintenance"), category="maintenance",
                                  label=f"{m.get('event_type', 'work').title()}: {m.get('description', '')[:80]}", ref_id=m.get("id")))
    events = [e for e in events if e.at]
    events.sort(key=lambda e: e.at)

    return ReplayBundle(
        case_id=case_id, window_start=timestamps[0] if timestamps else None, window_end=timestamps[-1] if timestamps else None,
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
