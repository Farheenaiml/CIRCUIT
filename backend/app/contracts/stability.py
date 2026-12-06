"""Rank Stability (Phase 5) contracts."""
from typing import Optional

from pydantic import BaseModel, Field


class StabilityRequest(BaseModel):
    analysis_id: str
    trials: int = Field(300, ge=20, le=2000)
    seed: int = Field(1337, ge=0)
    weight_jitter: float = Field(0.30, ge=0, le=1)
    drop_probability: float = Field(0.20, ge=0, le=0.8)


class StabilityFrequency(BaseModel):
    hypothesis_id: str
    title: str
    base_rank: int
    top1_count: int
    top3_count: int
    top1_frequency: float
    top3_frequency: float


class StabilityResult(BaseModel):
    analysis_id: str
    case_id: Optional[str] = None
    trials: int
    seed: int
    settings: dict
    base_leader: Optional[str] = None
    base_order: list[str]
    leader_changed_fraction: float
    fragile: bool
    fragility_threshold: float
    frequencies: list[StabilityFrequency]
    label: str
    note: str
