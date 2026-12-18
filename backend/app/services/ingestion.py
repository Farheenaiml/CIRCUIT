"""Phase 1 ingestion: store raw CSV, profile it with basic checks, register a dataset version."""
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import APIRouter, File, Form, Query, UploadFile
from starlette.concurrency import run_in_threadpool

from app.analytics.preprocessing import find_time_column, load_version_frame, parse_timestamps, read_csv_bytes
from app.contracts.common import Page
from app.contracts.data import (DataQualityReport, DatasetDetail, DatasetVersion, QualityCheck, SensorDataset,
                                TransformationLog)
from app.contracts.detection import DatasetSeries
from app.core.config import settings
from app.core.db import Col, get_db, transaction
from app.core.errors import AppError, NotFound
from app.core.workspace import workspace_storage_dir

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


def profile_csv(raw: bytes) -> dict:
    """Computes basic, deterministic data quality checks. Raises AppError if the file is not a usable CSV."""
    df = read_csv_bytes(raw)

    checks: list[QualityCheck] = []
    tcol = find_time_column(df)
    times, tinfo = parse_timestamps(df[tcol]) if tcol is not None else (None, {})
    numeric = [c for c in df.columns if c != tcol and pd.to_numeric(df[c], errors="coerce").notna().mean() >= 0.5]
    if tcol is None:
        raise AppError(422, "no_timestamp_column", "No timestamp column found (expected e.g. 'timestamp' or ISO datetimes).")
    if times is None or times.notna().sum() == 0:
        raise AppError(422, "invalid_timestamps", f"Timestamp column '{tcol}' contains no parseable timestamps.")
    if not numeric:
        raise AppError(422, "no_numeric_sensors", "No numeric sensor columns found.")

    missing = {str(c): int(df[c].isna().sum()) for c in df.columns}
    total_cells = max(1, df.shape[0] * df.shape[1])
    missing_ratio = sum(missing.values()) / total_cells

    checks.append(QualityCheck(name="timestamp_column", status="pass" if tcol else "fail",
                               detail=f"Detected '{tcol}'" + (f" (Unix epoch, {tinfo['unit']})" if tinfo.get("unit") else "") if tcol else "No timestamp column detected"))
    dup = 0
    median_s = None
    t_start = t_end = None
    if times is not None:
        bad = int(times.isna().sum())
        checks.append(QualityCheck(name="timestamp_parse", status="pass" if bad == 0 else "warn",
                                   detail=f"{bad} unparseable timestamps"))
        valid = times.dropna()
        dup = int(valid.duplicated().sum())
        checks.append(QualityCheck(name="duplicate_timestamps", status="pass" if dup == 0 else "warn", detail=f"{dup} duplicates"))
        mono = bool(valid.is_monotonic_increasing)
        checks.append(QualityCheck(name="monotonic_time", status="pass" if mono else "warn",
                                   detail="Timestamps increase monotonically" if mono else "Timestamps are not sorted"))
        if len(valid) >= 1:
            t_start, t_end = valid.min().to_pydatetime(), valid.max().to_pydatetime()
        if len(valid) > 1:
            median_s = float(valid.sort_values().diff().dt.total_seconds().median())
    checks.append(QualityCheck(name="numeric_channels", status="pass" if numeric else "fail",
                               detail=f"{len(numeric)} numeric sensor columns"))
    checks.append(QualityCheck(name="missing_values", status="pass" if missing_ratio == 0 else ("warn" if missing_ratio < 0.05 else "fail"),
                               detail=f"{missing_ratio:.2%} of cells empty"))
    preview = df.head(8).astype(object).where(df.head(8).notna(), None).to_dict(orient="records")
    return dict(df=df, timestamp_column=tcol, numeric=[str(c) for c in numeric], missing=missing, duplicates=dup,
                median_s=median_s, t_start=t_start, t_end=t_end, checks=checks, preview=preview)


async def register_dataset(raw: bytes, filename: str, name: str, asset_id: Optional[str], origin: str,
                           dataset_id: Optional[str] = None, provenance: Optional[dict] = None,
                           new_version_of: Optional[SensorDataset] = None) -> DatasetDetail:
    prof = profile_csv(raw)
    db = get_db()
    now = datetime.now(timezone.utc)
    if new_version_of:
        dataset_id, vnum = new_version_of.id, new_version_of.current_version + 1
        asset_id = asset_id or new_version_of.asset_id
    else:
        dataset_id, vnum = dataset_id or f"DS-{uuid.uuid4().hex[:8].upper()}", 1
    version_id = f"{dataset_id}-v{vnum}"
    storage_root = workspace_storage_dir()
    folder = storage_root / "datasets" / dataset_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"v{vnum}.csv"
    path.write_bytes(raw)

    if new_version_of:
        dataset = new_version_of.model_copy(update={"current_version": vnum, "name": name or new_version_of.name})
    else:
        dataset = SensorDataset(id=dataset_id, asset_id=asset_id, name=name, origin=origin, current_version=1, created_at=now,
                                synthetic=origin == "synthetic_seed",
                                provenance=provenance or {"source": f"upload:{filename}", "generator": "user_upload", "generated_at": now})
    version = DatasetVersion(id=version_id, dataset_id=dataset_id, version=vnum, original_filename=filename,
                             file_path=str(path.relative_to(storage_root)), file_size_bytes=len(raw),
                             sha256=hashlib.sha256(raw).hexdigest(), row_count=int(prof["df"].shape[0]),
                             columns=[str(c) for c in prof["df"].columns], time_start=prof["t_start"], time_end=prof["t_end"],
                             created_at=now)
    quality = DataQualityReport(id=f"DQ-{version_id}", dataset_version_id=version_id, timestamp_column=prof["timestamp_column"],
                                numeric_columns=prof["numeric"], missing_by_column=prof["missing"],
                                duplicate_timestamps=prof["duplicates"], median_interval_seconds=prof["median_s"],
                                checks=prof["checks"], created_at=now)
    log = TransformationLog(id=f"TL-{version_id}-0", dataset_version_id=version_id, step="raw_ingest",
                            params={"stored_as": version.file_path, "parser": "pandas.read_csv", "version": vnum}, created_at=now)
    # Child records first, dataset record last; roll back everything for this version on failure.
    try:
        async with transaction(db):
            await db[Col.VERSIONS].replace_one({"id": version_id}, version.to_mongo(), upsert=True)
            await db[Col.QUALITY].replace_one({"id": quality.id}, quality.to_mongo(), upsert=True)
            await db[Col.TRANSFORMS].replace_one({"id": log.id}, log.to_mongo(), upsert=True)
            await db[Col.DATASETS].replace_one({"id": dataset_id}, dataset.to_mongo(), upsert=True)
    except Exception:
        if settings.database_backend != "sqlite":
            await db[Col.QUALITY].delete_one({"id": quality.id})
            await db[Col.TRANSFORMS].delete_one({"id": log.id})
            await db[Col.VERSIONS].delete_one({"id": version_id})
        path.unlink(missing_ok=True)
        raise
    versions = [DatasetVersion.from_mongo(v) for v in await db[Col.VERSIONS].find({"dataset_id": dataset_id}).sort("version", 1).to_list(100)]
    return DatasetDetail(dataset=dataset, versions=versions, quality=quality, transformations=[log], preview_rows=prof["preview"])


@router.post("/datasets", response_model=DatasetDetail, status_code=201, summary="Upload a sensor CSV")
async def upload_dataset(file: UploadFile = File(...), name: str = Form(...), asset_id: Optional[str] = Form(None),
                         dataset_id: Optional[str] = Form(None, description="Existing uploaded dataset to add a new version to")):
    if not (file.filename or "").lower().endswith(".csv"):
        raise AppError(400, "unsupported_file_type", "Only .csv files are accepted.")
    raw = await file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise AppError(413, "file_too_large", f"File exceeds {settings.max_upload_mb} MB limit.")
    if asset_id:
        if not await get_db()[Col.ASSETS].find_one({"id": asset_id}):
            raise NotFound("asset", asset_id)
    parent = None
    if dataset_id:
        parent = SensorDataset.from_mongo(await get_db()[Col.DATASETS].find_one({"id": dataset_id}))
        if not parent:
            raise NotFound("dataset", dataset_id)
        if parent.origin != "uploaded":
            raise AppError(400, "dataset_not_versionable", "Seeded datasets cannot receive new versions; upload as a new dataset.")
    return await register_dataset(raw, file.filename, name.strip() or file.filename, asset_id or None, "uploaded", new_version_of=parent)


@router.get("/datasets/{dataset_id}/series", response_model=DatasetSeries, summary="Preprocessed (UTC, cleaned) series for a dataset version")
async def get_dataset_series(dataset_id: str, version: Optional[int] = None, max_points: int = Query(1500, ge=50, le=20000)):
    db = get_db()
    ds = SensorDataset.from_mongo(await db[Col.DATASETS].find_one({"id": dataset_id}))
    if not ds:
        raise NotFound("dataset", dataset_id)
    v = DatasetVersion.from_mongo(await db[Col.VERSIONS].find_one({"dataset_id": dataset_id, "version": version or ds.current_version}))
    if not v:
        raise NotFound("dataset_version", f"{dataset_id} v{version}")
    frame, lineage = await run_in_threadpool(load_version_frame, workspace_storage_dir(), v.file_path, 1)
    step = max(1, -(-len(frame) // max_points))
    sub = frame.iloc[::step]
    channels = [{"sensor_key": str(c), "values": [None if pd.isna(x) else float(x) for x in sub[c]]} for c in sub.columns]
    return DatasetSeries(dataset_id=ds.id, dataset_version_id=v.id, timestamps=list(sub.index.to_pydatetime()), channels=channels,
                         lineage=lineage, downsample_step=step)


@router.get("/datasets", response_model=Page[SensorDataset], summary="List datasets")
async def list_datasets(asset_id: Optional[str] = None):
    q = {"asset_id": asset_id} if asset_id else {}
    docs = await get_db()[Col.DATASETS].find(q).sort("created_at", -1).to_list(500)
    items = [SensorDataset.from_mongo(d) for d in docs]
    return Page[SensorDataset](items=items, total=len(items))


@router.get("/datasets/{dataset_id}", response_model=DatasetDetail, summary="Dataset detail with quality report")
async def get_dataset(dataset_id: str):
    db = get_db()
    ds = SensorDataset.from_mongo(await db[Col.DATASETS].find_one({"id": dataset_id}))
    if not ds:
        raise NotFound("dataset", dataset_id)
    versions = [DatasetVersion.from_mongo(v) for v in await db[Col.VERSIONS].find({"dataset_id": dataset_id}).sort("version", 1).to_list(100)]
    vid = versions[-1].id if versions else None
    quality = DataQualityReport.from_mongo(await db[Col.QUALITY].find_one({"dataset_version_id": vid})) if vid else None
    logs = [TransformationLog.from_mongo(t) for t in await db[Col.TRANSFORMS].find({"dataset_version_id": vid}).to_list(100)] if vid else []
    preview = []
    if versions:
        path = workspace_storage_dir() / versions[-1].file_path
        if Path(path).exists():
            df = pd.read_csv(path, nrows=8)
            preview = df.astype(object).where(df.notna(), None).to_dict(orient="records")
    return DatasetDetail(dataset=ds, versions=versions, quality=quality, transformations=logs, preview_rows=preview)
