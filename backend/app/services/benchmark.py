"""Reproducible, in-memory fault injection evaluated by the production detectors."""
import hashlib
from datetime import datetime, timezone
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.analytics.detectors import detect
from app.contracts.common import ModuleStatus
from app.contracts.detection import DetectorName
from app.core.errors import AppError

FaultType = Literal["bearing_wear", "lubricant_degradation", "sensor_drift", "filter_fouling"]

router = APIRouter(prefix="/benchmark", tags=["fault injection lab"])
FAULT_LABELS = {
    "bearing_wear": "Bearing wear",
    "lubricant_degradation": "Lubricant degradation",
    "sensor_drift": "Sensor drift",
    "filter_fouling": "Filter fouling",
}


class BenchmarkRequest(BaseModel):
    fault_type: FaultType
    detectors: list[DetectorName] = Field(default_factory=lambda: ["robust_z", "isolation_forest"], min_length=1, max_length=2)
    seed: int = Field(default=2026, ge=0, le=2**32 - 1)


class FaultInterval(BaseModel):
    start: str
    end: str
    affected_sensors: list[str]


class DetectorBenchmarkResult(BaseModel):
    detector: DetectorName
    threshold: float
    precision: float
    recall: float
    f1: float
    detection_delay_minutes: int | None
    detected_fault_points: int
    fault_intervals: list[FaultInterval]
    trip_at: str


class BenchmarkResponse(BaseModel):
    scenario_id: str
    fault_type: FaultType
    fault_label: str
    seed: int
    synthetic: bool
    row_count: int
    injected_at: str
    trip_at: str
    results: list[DetectorBenchmarkResult]
    disclaimer: str
    computed_at: str


def _scenario(fault_type: FaultType, seed: int) -> tuple[pd.DataFrame, int, int]:
    rng = np.random.default_rng(seed)
    count, fault_start, trip_index = 420, 240, 380
    timestamps = pd.date_range("2026-01-01", periods=count, freq="min", tz="UTC")
    frame = pd.DataFrame(
        {
            "vibration": 2.4 + rng.normal(0, 0.03, count),
            "oil_pressure": 3.1 + rng.normal(0, 0.02, count),
            "temperature": 92 + rng.normal(0, 0.3, count),
            "flow_rate": 12 + rng.normal(0, 0.1, count),
        },
        index=timestamps,
    )
    affected = slice(fault_start, trip_index)
    progression = np.linspace(0, 1, trip_index - fault_start)
    if fault_type == "bearing_wear":
        frame.loc[timestamps[affected], "vibration"] += 1.2 * progression
        frame.loc[timestamps[affected], "temperature"] += 4.0 * progression
    elif fault_type == "lubricant_degradation":
        frame.loc[timestamps[affected], "vibration"] += 0.7 * progression
        frame.loc[timestamps[affected], "temperature"] += 3.5 * progression
        frame.loc[timestamps[affected], "oil_pressure"] -= 0.6 * progression
    elif fault_type == "sensor_drift":
        frame.loc[timestamps[affected], "vibration"] += 1.2 * progression
    else:
        frame.loc[timestamps[affected], "flow_rate"] -= 3.0 * progression
        frame.loc[timestamps[affected], "oil_pressure"] -= 0.8 * progression
    frame.iloc[trip_index:, :] = 0.0
    return frame, fault_start, trip_index


def _evaluate(fault_type: FaultType, detectors: list[DetectorName], seed: int) -> BenchmarkResponse:
    frame, fault_start, trip_index = _scenario(fault_type, seed)
    trip_at = frame.index[trip_index]
    ground_truth = np.zeros(len(frame), dtype=bool)
    ground_truth[fault_start:trip_index] = True
    results = []
    for detector in detectors:
        threshold = 0.95 if detector == "isolation_forest" else None
        detected = detect(frame, detector, threshold, 0.4, trip_at)
        predicted = np.zeros(len(frame), dtype=bool)
        intervals = []
        for interval in detected.intervals:
            if interval.kind != "fault":
                continue
            predicted[interval.start_idx:interval.end_idx + 1] = True
            intervals.append({
                "start": frame.index[interval.start_idx].isoformat(),
                "end": frame.index[interval.end_idx].isoformat(),
                "affected_sensors": interval.affected,
            })
        true_positive = int(np.count_nonzero(predicted & ground_truth))
        false_positive = int(np.count_nonzero(predicted & ~ground_truth))
        false_negative = int(np.count_nonzero(~predicted & ground_truth))
        precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
        recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
        first_detected = int(np.flatnonzero(predicted & ground_truth)[0]) if np.any(predicted & ground_truth) else None
        results.append({
            "detector": detector,
            "threshold": detected.threshold,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0,
            "detection_delay_minutes": first_detected - fault_start if first_detected is not None else None,
            "detected_fault_points": int(predicted.sum()),
            "fault_intervals": intervals,
            "trip_at": trip_at.isoformat(),
        })
    scenario_hash = hashlib.sha256(f"{fault_type}:{seed}:{','.join(sorted(detectors))}".encode()).hexdigest()[:12].upper()
    return BenchmarkResponse(
        scenario_id=f"SIM-{scenario_hash}",
        fault_type=fault_type,
        fault_label=FAULT_LABELS[fault_type],
        seed=seed,
        synthetic=True,
        row_count=len(frame),
        injected_at=frame.index[fault_start].isoformat(),
        trip_at=trip_at.isoformat(),
        results=results,
        disclaimer="Metrics use synthetic injection labels only for evaluation. This lab does not alter stored datasets or create RCA evidence.",
        computed_at=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/status", response_model=ModuleStatus)
async def status() -> ModuleStatus:
    return ModuleStatus(
        module="benchmark",
        title="Fault injection lab",
        phase=8,
        status="implemented",
        description="Reproducible in-memory synthetic fault scenarios evaluated by the production anomaly detectors.",
        endpoints=["/api/benchmark/status", "/api/benchmark/evaluate"],
    )


@router.post("/evaluate", response_model=BenchmarkResponse)
async def evaluate(request: BenchmarkRequest) -> BenchmarkResponse:
    if len(set(request.detectors)) != len(request.detectors):
        raise AppError(422, "duplicate_detectors", "Each detector may appear only once.")
    return await run_in_threadpool(_evaluate, request.fault_type, request.detectors, request.seed)
