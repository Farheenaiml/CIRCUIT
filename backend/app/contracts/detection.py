from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.contracts.common import BaseDocument
from app.contracts.evidence import AnomalyInterval

DetectorName = Literal["robust_z", "isolation_forest"]


class LineageStep(BaseModel):
    step: str
    detail: str
    rows_in: int
    rows_out: int
    params: dict[str, Any] = Field(default_factory=dict)


class DetectionRequest(BaseModel):
    dataset_id: str
    version: Optional[int] = None
    detector: DetectorName = "robust_z"
    threshold: Optional[float] = Field(None, gt=0, description="robust_z: |z| threshold (default 3.5). isolation_forest: baseline score quantile (default 0.99).")
    baseline_fraction: float = Field(0.4, ge=0.1, le=0.8)
    smoothing_window: int = Field(3, ge=1, le=61)
    case_id: Optional[str] = None
    trip_at: Optional[datetime] = None


class SkippedSensor(BaseModel):
    sensor: str
    reason: str


class SensorBaseline(BaseModel):
    sensor: str
    median: float
    mad: float
    scale_used: float
    scale_method: Literal["mad", "mean_abs_dev", "std"]


class DetectionRun(BaseDocument):
    id: str
    dataset_id: str
    dataset_version_id: str
    dataset_version: int
    input_sha256: str
    asset_id: Optional[str] = None
    case_id: Optional[str] = None
    detector: DetectorName
    params: dict[str, Any]
    threshold: float
    threshold_basis: str
    status: Literal["complete", "failed"]
    n_rows: int
    n_operating_rows: int
    n_shutdown_rows: int
    baseline_start: datetime
    baseline_end: datetime
    baseline_rows: int
    trip_at: Optional[datetime] = None
    trip_source: Literal["request", "case", "detected_shutdown", "none"]
    sensors_analysed: list[str]
    sensors_skipped: list[SkippedSensor] = Field(default_factory=list)
    baselines: list[SensorBaseline] = Field(default_factory=list)
    contributions: dict[str, float] = Field(default_factory=dict)
    fault_interval_count: int
    shutdown_interval_count: int
    flagged_points: int
    lineage: list[LineageStep] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    execution_metrics: dict[str, Any] = Field(default_factory=dict)
    computed: bool = True
    input_origin: Optional[str] = None
    created_at: datetime


class ScoreSeries(BaseModel):
    timestamps: list[datetime]
    score: list[Optional[float]]
    state: list[Literal["baseline", "operating", "shutdown"]]
    downsample_step: int


class DetectionRunDetail(BaseModel):
    run: DetectionRun
    intervals: list[AnomalyInterval]
    scores: ScoreSeries


class DatasetSeries(BaseModel):
    dataset_id: str
    dataset_version_id: str
    timestamps: list[datetime]
    channels: list[dict[str, Any]]
    lineage: list[LineageStep]
    downsample_step: int
