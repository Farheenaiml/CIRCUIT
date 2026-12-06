"""Phase 5 Incident Replay contracts: time-synchronised playback of a case."""
from typing import Optional

from pydantic import BaseModel, Field


class ReplayChannel(BaseModel):
    sensor_key: str
    name: str
    unit: str
    values: list[Optional[float]]


class ReplaySensors(BaseModel):
    timestamps: list[str]
    downsample_step: int
    channels: list[ReplayChannel]


class ReplayInterval(BaseModel):
    id: str
    sensor_key: str
    start: str
    end: str
    label: str
    severity: str
    description: str


class ReplayEvent(BaseModel):
    at: str
    available_at: Optional[str] = None
    kind: str
    category: str
    label: str
    ref_id: Optional[str] = None


class ReplayEvidence(BaseModel):
    evidence_id: str
    title: str
    kind: str
    summary: str
    polarity: str
    available_at: Optional[str] = None
    observed_start: Optional[str] = None
    observed_end: Optional[str] = None
    source_type: Optional[str] = None
    source_id: Optional[str] = None
    content_hash: Optional[str] = None
    future_only: bool = Field(False, description="recorded after the trip; shows the end state, not a prior signal")


class ReplayBundle(BaseModel):
    case_id: str
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    window_start: Optional[str] = None
    window_end: Optional[str] = None
    trip_at: Optional[str] = None
    sensors: ReplaySensors
    intervals: list[ReplayInterval]
    events: list[ReplayEvent]
    evidence: list[ReplayEvidence]
    has_historical_snapshots: bool = False
    ranking_disclaimer: str


class ReplaySnapshot(BaseModel):
    case_id: str
    t: str
    sensor_cutoff_index: int
    visible_interval_ids: list[str]
    visible_event_count: int
    visible_evidence_ids: list[str]
    hidden_future_evidence_ids: list[str]
