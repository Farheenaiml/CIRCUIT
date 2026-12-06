"""Phase 1 ingestion: store raw CSV, profile it with basic checks, register a dataset version."""
import hashlib
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import pandas as pd
from fastapi import APIRouter, File, Form, UploadFile

from app.contracts.common import Page
from app.contracts.data import (DataQualityReport, DatasetDetail, DatasetVersion, QualityCheck, SensorDataset,
                                TransformationLog)
from app.core.config import settings
from app.core.db import Col, get_db
from app.core.errors import AppError, NotFound

router = APIRouter(prefix="/ingestion", tags=["ingestion"])

TIME_HINTS = ("timestamp", "time", "datetime", "date", "ts")


def _find_time_column(df: pd.DataFrame) -> Optional[str]:
    for col in df.columns:
        if str(col).strip().lower() in TIME_HINTS:
            return col
    for col in df.columns:
        if df[col].dtype == object:
            parsed = pd.to_datetime(df[col].head(50), errors="coerce", utc=True)
            if parsed.notna().mean() > 0.9:
                return col
    return None


def profile_csv(raw: bytes) -> dict:
    """Computes basic, deterministic data quality checks. Raises AppError if the file is not a usable CSV."""
    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception as exc:
        raise AppError(400, "csv_unreadable", f"Could not parse CSV: {exc}")
    if df.empty or len(df.columns) < 2:
        raise AppError(400, "csv_empty", "CSV must contain a header and at least two columns with data rows.")

    checks: list[QualityCheck] = []
    tcol = _find_time_column(df)
    times = pd.to_datetime(df[tcol], errors="coerce", utc=True) if tcol else None
    numeric = [c for c in df.columns if c != tcol and pd.api.types.is_numeric_dtype(df[c])]
    missing = {str(c): int(df[c].isna().sum()) for c in df.columns}
    total_cells = max(1, df.shape[0] * df.shape[1])
    missing_ratio = sum(missing.values()) / total_cells

    checks.append(QualityCheck(name="timestamp_column", status="pass" if tcol else "fail",
                               detail=f"Detected '{tcol}'" if tcol else "No timestamp column detected"))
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
        if len(valid) > 1:
            median_s = float(valid.sort_values().diff().dt.total_seconds().median())
            t_start, t_end = valid.min().to_pydatetime(), valid.max().to_pydatetime()
    checks.append(QualityCheck(name="numeric_channels", status="pass" if numeric else "fail",
                               detail=f"{len(numeric)} numeric sensor columns"))
    checks.append(QualityCheck(name="missing_values", status="pass" if missing_ratio == 0 else ("warn" if missing_ratio < 0.05 else "fail"),
                               detail=f"{missing_ratio:.2%} of cells empty"))
    preview = df.head(8).astype(object).where(df.head(8).notna(), None).to_dict(orient="records")
    return dict(df=df, timestamp_column=tcol, numeric=[str(c) for c in numeric], missing=missing, duplicates=dup,
                median_s=median_s, t_start=t_start, t_end=t_end, checks=checks, preview=preview)


async def register_dataset(raw: bytes, filename: str, name: str, asset_id: Optional[str], origin: str,
                           dataset_id: Optional[str] = None, provenance: Optional[dict] = None) -> DatasetDetail:
    prof = profile_csv(raw)
    db = get_db()
    now = datetime.now(timezone.utc)
    dataset_id = dataset_id or f"DS-{uuid.uuid4().hex[:8].upper()}"
    version_id = f"{dataset_id}-v1"
    folder = settings.storage_dir / "datasets" / dataset_id
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "v1.csv"
    path.write_bytes(raw)

    dataset = SensorDataset(id=dataset_id, asset_id=asset_id, name=name, origin=origin, current_version=1, created_at=now,
                            synthetic=origin == "synthetic_seed",
                            provenance=provenance or {"source": f"upload:{filename}", "generator": "user_upload", "generated_at": now})
    version = DatasetVersion(id=version_id, dataset_id=dataset_id, version=1, original_filename=filename,
                             file_path=str(path.relative_to(settings.storage_dir)), file_size_bytes=len(raw),
                             sha256=hashlib.sha256(raw).hexdigest(), row_count=int(prof["df"].shape[0]),
                             columns=[str(c) for c in prof["df"].columns], time_start=prof["t_start"], time_end=prof["t_end"],
                             created_at=now)
    quality = DataQualityReport(id=f"DQ-{version_id}", dataset_version_id=version_id, timestamp_column=prof["timestamp_column"],
                                numeric_columns=prof["numeric"], missing_by_column=prof["missing"],
                                duplicate_timestamps=prof["duplicates"], median_interval_seconds=prof["median_s"],
                                checks=prof["checks"], created_at=now)
    log = TransformationLog(id=f"TL-{version_id}-0", dataset_version_id=version_id, step="raw_ingest",
                            params={"stored_as": version.file_path, "parser": "pandas.read_csv"}, created_at=now)
    await db[Col.DATASETS].replace_one({"id": dataset_id}, dataset.to_mongo(), upsert=True)
    await db[Col.VERSIONS].replace_one({"id": version_id}, version.to_mongo(), upsert=True)
    await db[Col.QUALITY].replace_one({"id": quality.id}, quality.to_mongo(), upsert=True)
    await db[Col.TRANSFORMS].replace_one({"id": log.id}, log.to_mongo(), upsert=True)
    return DatasetDetail(dataset=dataset, versions=[version], quality=quality, transformations=[log], preview_rows=prof["preview"])


@router.post("/datasets", response_model=DatasetDetail, status_code=201, summary="Upload a sensor CSV")
async def upload_dataset(file: UploadFile = File(...), name: str = Form(...), asset_id: Optional[str] = Form(None)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise AppError(400, "unsupported_file_type", "Only .csv files are accepted in Phase 1.")
    raw = await file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise AppError(413, "file_too_large", f"File exceeds {settings.max_upload_mb} MB limit.")
    if asset_id:
        if not await get_db()[Col.ASSETS].find_one({"id": asset_id}, {"_id": 1}):
            raise NotFound("asset", asset_id)
    return await register_dataset(raw, file.filename, name.strip() or file.filename, asset_id or None, "uploaded")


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
        path = settings.storage_dir / versions[-1].file_path
        if Path(path).exists():
            df = pd.read_csv(path, nrows=8)
            preview = df.astype(object).where(df.notna(), None).to_dict(orient="records")
    return DatasetDetail(dataset=ds, versions=versions, quality=quality, transformations=logs, preview_rows=preview)
