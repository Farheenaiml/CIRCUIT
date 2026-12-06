"""Preprocessing: UTC timestamp normalisation, de-duplication, numeric coercion, gap filling, smoothing — with lineage."""
import io
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

from app.contracts.detection import LineageStep
from app.core.errors import AppError

TIME_HINTS = ("timestamp", "time", "datetime", "date", "ts", "epoch", "unix_time")


def _epoch_unit(values: pd.Series) -> str:
    m = float(np.nanmedian(np.abs(values.to_numpy(dtype=float))))
    if m > 1e17:
        return "ns"
    if m > 1e14:
        return "us"
    if m > 1e11:
        return "ms"
    return "s"


def parse_timestamps(col: pd.Series) -> tuple[pd.Series, dict]:
    """Parse a column to tz-aware UTC timestamps. Numeric columns are treated as Unix epochs (unit inferred by magnitude)."""
    numeric = pd.to_numeric(col, errors="coerce")
    if col.dtype != object or numeric.notna().mean() > 0.95:
        if numeric.notna().any():
            unit = _epoch_unit(numeric.dropna())
            return pd.to_datetime(numeric, unit=unit, utc=True, errors="coerce"), {"format": "unix_epoch", "unit": unit}
    parsed = pd.to_datetime(col, utc=True, errors="coerce", format="mixed")
    return parsed, {"format": "datetime_string", "unit": None}


def find_time_column(df: pd.DataFrame) -> Optional[str]:
    for c in df.columns:
        if str(c).strip().lower() in TIME_HINTS:
            return c
    for c in df.columns:
        if df[c].dtype == object:
            parsed = pd.to_datetime(df[c].head(50), errors="coerce", utc=True, format="mixed")
            if parsed.notna().mean() > 0.9:
                return c
    return None


def read_csv_bytes(raw: bytes) -> pd.DataFrame:
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise AppError(400, "csv_unreadable", f"Could not parse CSV: {exc}")
    if df.empty or len(df.columns) < 2:
        raise AppError(400, "csv_empty", "CSV must contain a header and at least two columns with data rows.")
    return df


def preprocess(df: pd.DataFrame, smoothing_window: int = 1, interpolate_limit: int = 3) -> tuple[pd.DataFrame, list[LineageStep]]:
    """Returns a UTC-indexed numeric frame plus the ordered list of transformations applied."""
    lineage: list[LineageStep] = []
    tcol = find_time_column(df)
    if tcol is None:
        raise AppError(422, "no_timestamp_column", "No timestamp column found (expected e.g. 'timestamp' or ISO datetimes).")
    n0 = len(df)
    ts, info = parse_timestamps(df[tcol])
    frame = df.drop(columns=[tcol]).copy()
    frame.index = pd.DatetimeIndex(ts, name="timestamp")
    frame = frame[frame.index.notna()]
    lineage.append(LineageStep(step="parse_timestamps_utc", detail=f"Parsed '{tcol}' as {info['format']}" + (f" ({info['unit']})" if info["unit"] else "") + f"; dropped {n0 - len(frame)} unparseable rows",
                               rows_in=n0, rows_out=len(frame), params={"column": str(tcol), **info}))

    n = len(frame)
    kept, dropped = [], []
    for c in frame.columns:
        num = pd.to_numeric(frame[c], errors="coerce")
        if num.notna().mean() >= 0.5:
            frame[c] = num.astype(float)
            kept.append(str(c))
        else:
            dropped.append(str(c))
    frame = frame[kept]
    lineage.append(LineageStep(step="coerce_numeric", detail=f"{len(kept)} numeric sensor columns kept" + (f"; dropped non-numeric: {', '.join(dropped)}" if dropped else ""),
                               rows_in=n, rows_out=n, params={"kept": kept, "dropped": dropped}))
    if not kept:
        raise AppError(422, "no_numeric_sensors", "No numeric sensor columns found.")

    n = len(frame)
    frame = frame.sort_index()
    lineage.append(LineageStep(step="sort_chronological", detail="Sorted rows by UTC timestamp", rows_in=n, rows_out=n))

    dup = int(frame.index.duplicated().sum())
    if dup:
        frame = frame.groupby(level=0).mean()
    lineage.append(LineageStep(step="deduplicate_timestamps", detail=f"Averaged {dup} duplicate-timestamp rows", rows_in=n, rows_out=len(frame), params={"strategy": "mean"}))

    missing_before = int(frame.isna().sum().sum())
    if missing_before:
        frame = frame.interpolate(method="time", limit=interpolate_limit, limit_area="inside")
    missing_after = int(frame.isna().sum().sum())
    lineage.append(LineageStep(step="fill_gaps", detail=f"Time-interpolated {missing_before - missing_after} of {missing_before} missing values (max {interpolate_limit} consecutive); {missing_after} left as missing",
                               rows_in=len(frame), rows_out=len(frame), params={"method": "time", "limit": interpolate_limit}))

    if smoothing_window > 1:
        frame = frame.rolling(window=smoothing_window, center=False, min_periods=1).median()
        lineage.append(LineageStep(step="rolling_median", detail=f"Trailing rolling median, window {smoothing_window} points (uses past readings only)",
                                   rows_in=len(frame), rows_out=len(frame), params={"window": smoothing_window}))
    return frame, lineage


def load_version_frame(storage_dir: Path, file_path: str, smoothing_window: int = 1) -> tuple[pd.DataFrame, list[LineageStep]]:
    path = storage_dir / file_path
    if not path.exists():
        raise AppError(404, "dataset_file_missing", f"Stored file '{file_path}' is missing.")
    return preprocess(read_csv_bytes(path.read_bytes()), smoothing_window=smoothing_window)
