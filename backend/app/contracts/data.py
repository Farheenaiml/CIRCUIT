from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.contracts.common import BaseDocument, DataOrigin, Provenance


class SensorDataset(BaseDocument):
    id: str
    asset_id: Optional[str] = None
    name: str
    origin: DataOrigin
    current_version: int
    created_at: datetime
    synthetic: bool
    provenance: Provenance


class DatasetVersion(BaseDocument):
    id: str
    dataset_id: str
    version: int
    original_filename: str
    file_path: str
    file_size_bytes: int
    sha256: str
    row_count: int
    columns: list[str]
    time_start: Optional[datetime] = None
    time_end: Optional[datetime] = None
    created_at: datetime


class QualityCheck(BaseModel):
    name: str
    status: Literal["pass", "warn", "fail"]
    detail: str


class DataQualityReport(BaseDocument):
    id: str
    dataset_version_id: str
    computed: bool = True
    method: str = "phase1_basic_checks"
    timestamp_column: Optional[str] = None
    numeric_columns: list[str] = Field(default_factory=list)
    missing_by_column: dict[str, int] = Field(default_factory=dict)
    duplicate_timestamps: int = 0
    median_interval_seconds: Optional[float] = None
    checks: list[QualityCheck] = Field(default_factory=list)
    created_at: datetime


class TransformationLog(BaseDocument):
    id: str
    dataset_version_id: str
    step: str
    params: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    phase: int = 1


class DatasetDetail(BaseModel):
    dataset: SensorDataset
    versions: list[DatasetVersion]
    quality: Optional[DataQualityReport] = None
    transformations: list[TransformationLog] = Field(default_factory=list)
    preview_rows: list[dict[str, Any]] = Field(default_factory=list)
