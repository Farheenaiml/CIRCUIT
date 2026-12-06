"""Anomaly detectors: Robust Z-score (median/MAD) and Isolation Forest. Parameters are fitted on a chronological baseline only."""
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from app.core.errors import AppError

MIN_ROWS = 30
MIN_BASELINE = 20
SHUTDOWN_Z = -6.0
SHUTDOWN_SENSOR_FRACTION = 0.5
SENSOR_Z = 3.5
MIN_INTERVAL_POINTS = 3
MERGE_GAP = 2


@dataclass
class Interval:
    start_idx: int
    end_idx: int
    kind: str  # "fault" | "shutdown"
    peak: float = 0.0
    mean: float = 0.0
    contributions: dict = field(default_factory=dict)
    affected: list = field(default_factory=list)


@dataclass
class DetectionResult:
    score: np.ndarray
    state: np.ndarray
    threshold: float
    threshold_basis: str
    baselines: list
    skipped: list
    analysed: list
    intervals: list
    contributions: dict
    baseline_slice: tuple
    flagged_points: int
    warnings: list
    trip_idx: Optional[int]


def _scale(x: np.ndarray):
    x = x[~np.isnan(x)]
    if len(x) < MIN_BASELINE:
        return None
    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med)))
    if mad > 0:
        return med, mad, 1.4826 * mad, "mad"
    mean_abs = float(np.mean(np.abs(x - med)))
    if mean_abs > 0:
        return med, mad, 1.2533 * mean_abs, "mean_abs_dev"
    std = float(np.std(x))
    if std > 0:
        return med, mad, std, "std"
    return None


def _fit(values: np.ndarray, rows: np.ndarray, sensors: list[str]):
    stats, skipped = {}, []
    for j, s in enumerate(sensors):
        base = values[rows, j]
        if np.isnan(base).mean() > 0.5:
            skipped.append({"sensor": s, "reason": "more than 50% missing in baseline window"})
            continue
        st = _scale(base)
        if st is None:
            skipped.append({"sensor": s, "reason": "constant (zero spread) in baseline window"})
            continue
        stats[s] = st
    return stats, skipped


def _zmatrix(values: np.ndarray, sensors: list[str], stats: dict) -> tuple[np.ndarray, list[str]]:
    cols = [s for s in sensors if s in stats]
    z = np.column_stack([(values[:, sensors.index(s)] - stats[s][0]) / stats[s][2] for s in cols])
    return z, cols


def _runs(mask: np.ndarray, merge_gap: int, min_len: int) -> list[tuple[int, int]]:
    idx = np.flatnonzero(mask)
    if not len(idx):
        return []
    runs, start, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if i - prev > merge_gap + 1:
            runs.append((start, prev))
            start = i
        prev = i
    runs.append((start, prev))
    return [(a, b) for a, b in runs if b - a + 1 >= min_len]


def _shutdown_mask(z: np.ndarray) -> np.ndarray:
    low = np.nan_to_num(z, nan=0.0) < SHUTDOWN_Z
    return low.mean(axis=1) >= SHUTDOWN_SENSOR_FRACTION


def detect(frame: pd.DataFrame, detector: str, threshold: Optional[float], baseline_fraction: float,
           trip_at: Optional[pd.Timestamp]) -> DetectionResult:
    n = len(frame)
    if n < MIN_ROWS:
        raise AppError(422, "insufficient_data", f"At least {MIN_ROWS} rows are required for detection; dataset has {n}.")
    sensors = [str(c) for c in frame.columns]
    values = frame.to_numpy(dtype=float)
    times = frame.index
    warnings: list[str] = []
    trip_idx = int(np.searchsorted(times, trip_at)) if trip_at is not None else None
    if trip_idx is not None and trip_idx <= 0:
        warnings.append("Trip time precedes the data; it is ignored for baseline selection.")
        trip_idx = None

    # Pass 1: provisional stats on the first chronological slice, used only to locate shutdown rows.
    limit = trip_idx if trip_idx is not None else n
    first = np.arange(0, max(MIN_BASELINE, int(limit * baseline_fraction)))
    stats, _ = _fit(values, first, sensors)
    if not stats:
        raise AppError(422, "no_usable_sensors", "Every sensor is constant or mostly missing in the baseline window.")
    z0, _ = _zmatrix(values, sensors, stats)
    shutdown = _shutdown_mask(z0)

    # Pass 2: baseline = earliest operating rows before the trip (chronological; no future data).
    operating_idx = np.flatnonzero(~shutdown[:limit])
    n_base = int(len(operating_idx) * baseline_fraction)
    if n_base < MIN_BASELINE:
        raise AppError(422, "insufficient_baseline", f"Baseline needs at least {MIN_BASELINE} operating rows before the trip; found {n_base}.")
    base_rows = operating_idx[:n_base]
    stats, skipped = _fit(values, base_rows, sensors)
    if not stats:
        raise AppError(422, "no_usable_sensors", "Every sensor is constant or mostly missing in the baseline window.")
    z, cols = _zmatrix(values, sensors, stats)
    shutdown = _shutdown_mask(z)
    absz = np.abs(z)

    if detector == "robust_z":
        thr = threshold or SENSOR_Z
        score = np.nanmax(np.where(np.isnan(absz), -np.inf, absz), axis=1)
        score[np.isinf(score)] = np.nan
        basis = f"max |robust z| across sensors > {thr}"
    elif detector == "isolation_forest":
        q = threshold if threshold and threshold < 1 else 0.99
        X = np.nan_to_num(z, nan=0.0)
        model = IsolationForest(n_estimators=200, random_state=42, contamination="auto")
        model.fit(X[base_rows])
        score = -model.score_samples(X)
        thr = float(np.quantile(score[base_rows], q))
        basis = f"isolation score above the {q:.0%} quantile of baseline scores ({thr:.4f})"
    else:
        raise AppError(400, "unknown_detector", f"Unknown detector '{detector}'.")

    state = np.full(n, "operating", dtype=object)
    state[base_rows] = "baseline"
    state[shutdown] = "shutdown"
    if trip_idx is None and shutdown.any():
        first_shut = int(np.flatnonzero(shutdown)[0])
        if first_shut > base_rows[-1]:
            trip_idx = first_shut
    flagged = (np.nan_to_num(score, nan=0.0) > thr) & ~shutdown
    if trip_idx is not None:
        flagged[trip_idx:] = False  # rows at/after the known trip are post-trip behaviour, never fault candidates

    intervals: list[Interval] = []
    total = np.zeros(len(cols))
    fault_runs = []
    for a, b in _runs(flagged, MERGE_GAP, MIN_INTERVAL_POINTS):
        # never let a merged run bridge shutdown rows: split on them
        start = a
        for i in range(a, b + 2):
            if i > b or shutdown[i]:
                if i - start >= MIN_INTERVAL_POINTS:
                    fault_runs.append((start, i - 1))
                start = i + 1
    for a, b in fault_runs:
        seg = absz[a:b + 1]
        sums = np.nansum(seg, axis=0)
        total += sums
        share = sums / sums.sum() if sums.sum() > 0 else sums
        contrib = {cols[j]: round(float(share[j]), 4) for j in np.argsort(-share)}
        affected = [cols[j] for j in np.argsort(-share) if np.nanmax(seg[:, j]) > SENSOR_Z]
        s = score[a:b + 1]
        intervals.append(Interval(a, b, "fault", float(np.nanmax(s)), float(np.nanmean(s)), contrib, affected))
    for a, b in _runs(shutdown, 0, MIN_INTERVAL_POINTS):
        intervals.append(Interval(a, b, "shutdown"))
    intervals.sort(key=lambda iv: iv.start_idx)

    overall = {cols[j]: round(float(total[j] / total.sum()), 4) for j in np.argsort(-total)} if total.sum() > 0 else {}
    baselines = [{"sensor": s, "median": stats[s][0], "mad": stats[s][1], "scale_used": stats[s][2], "scale_method": stats[s][3]} for s in cols]
    return DetectionResult(score=score, state=state, threshold=float(thr), threshold_basis=basis, baselines=baselines, skipped=skipped,
                           analysed=cols, intervals=intervals, contributions=overall, baseline_slice=(int(base_rows[0]), int(base_rows[-1])),
                           flagged_points=int(flagged.sum()), warnings=warnings, trip_idx=trip_idx)
