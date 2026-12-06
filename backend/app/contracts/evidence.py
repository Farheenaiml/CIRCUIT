from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

from app.contracts.common import BaseDocument, Provenance

EvidenceKind = Literal[
    "sensor_anomaly", "maintenance_record", "alarm_event", "operator_log", "inspection_finding", "spec_reference"
]
Polarity = Literal["supports", "contradicts", "neutral"]


class SourceReference(BaseModel):
    source_type: Literal["sensor_series", "maintenance_event", "alarm_log", "operator_log", "document", "inspection"]
    source_id: str
    locator: Optional[str] = None
    excerpt: Optional[str] = None


class EvidenceItem(BaseDocument):
    evidence_id: str
    case_id: str
    kind: EvidenceKind
    title: str
    summary: str
    source: SourceReference
    observed_start: Optional[datetime] = None
    observed_end: Optional[datetime] = None
    recorded_at: datetime
    hypothesis_ids: list[str] = Field(default_factory=list)
    polarity: Polarity
    contribution: float = Field(ge=-1, le=1)
    contribution_basis: Literal["seeded_prior", "computed"] = "seeded_prior"
    content_hash: str
    synthetic: bool = True
    provenance: Provenance


class AnomalyInterval(BaseDocument):
    id: str
    case_id: Optional[str] = None
    asset_id: str
    sensor_key: str
    start: datetime
    end: datetime
    label: Literal["normal", "abnormal", "shutdown"]
    severity: Literal["low", "medium", "high"]
    description: str
    method: Literal["seeded_label", "detector"] = "seeded_label"
    score: Optional[float] = None
    synthetic: bool = True
    run_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    detector: Optional[str] = None
    phase: Optional[Literal["pre_trip", "post_trip", "no_trip_reference"]] = None
    affected_sensors: list[str] = Field(default_factory=list)
    contributions: dict[str, float] = Field(default_factory=dict)
    n_points: Optional[int] = None
