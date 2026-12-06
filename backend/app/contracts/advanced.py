"""Contracts for Phase 6-8 modules. Defined now so later phases extend, not rewrite."""
from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import Field

from app.contracts.common import BaseDocument


class CounterfactualScenario(BaseDocument):
    id: str
    case_id: str
    hypothesis_id: str
    intervention: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    predicted_outcome: Optional[str] = None
    delta_score: Optional[float] = None
    status: Literal["pending", "running", "complete", "failed"] = "pending"
    created_at: datetime


class StabilityRun(BaseDocument):
    id: str
    case_id: str
    perturbation: str
    n_trials: int
    rank_agreement: Optional[float] = None
    top1_stability: Optional[float] = None
    status: Literal["pending", "running", "complete", "failed"] = "pending"
    created_at: datetime


class LedgerRecord(BaseDocument):
    id: str
    case_id: str
    sequence: int
    action: str
    actor: str
    payload_hash: str
    previous_hash: Optional[str] = None
    record_hash: str
    created_at: datetime


class BenchmarkRun(BaseDocument):
    id: str
    name: str
    fault_type: str
    injected_cause: str
    detected_cause: Optional[str] = None
    top_k_hit: Optional[bool] = None
    time_to_answer_s: Optional[float] = None
    status: Literal["pending", "running", "complete", "failed"] = "pending"
    created_at: datetime
