from datetime import datetime
from math import isfinite
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.contracts.common import BaseDocument
from app.contracts.rca import ScoreBreakdown


class CfRequest(BaseModel):
    analysis_id: str
    disabled_refs: list[str] = Field(default_factory=list)
    weights: Optional[dict[str, float]] = Field(None, description="temporal/sensor/maintenance/rules; normalised to sum 1")
    penalty_weight: Optional[float] = Field(None, ge=0, le=1, allow_inf_nan=False)

    @field_validator("weights")
    @classmethod
    def validate_weights(cls, value: Optional[dict[str, float]]) -> Optional[dict[str, float]]:
        if value is None:
            return value
        allowed = {"temporal", "sensor", "maintenance", "rules"}
        unknown = sorted(set(value) - allowed)
        if unknown:
            raise ValueError(f"Unsupported weight key(s): {', '.join(unknown)}.")
        if any(not isfinite(weight) or weight < 0 for weight in value.values()):
            raise ValueError("Weights must be finite, non-negative numbers.")
        if not any(weight > 0 for weight in value.values()):
            raise ValueError("At least one weight must be greater than zero.")
        return value

    @field_validator("disabled_refs")
    @classmethod
    def validate_disabled_refs(cls, value: list[str]) -> list[str]:
        if any(not ref.strip() for ref in value):
            raise ValueError("disabled_refs must contain non-empty record IDs.")
        return value


class CfScenarioCreate(CfRequest):
    name: str = Field(..., min_length=1, max_length=80)


class PoolItem(BaseModel):
    ref_id: str
    ref_type: str
    kind: Optional[str] = None
    label: str
    observed_at: Optional[datetime] = None
    cited_by: list[str] = Field(default_factory=list)


class RankRow(BaseModel):
    hypothesis_id: str
    title: str
    rank: int
    score: float
    confidence: str
    breakdown: ScoreBreakdown
    supporting_evidence_ids: list[str]
    contradicting_evidence_ids: list[str]


class CfDelta(BaseModel):
    hypothesis_id: str
    title: str
    original_rank: int
    modified_rank: int
    original_score: float
    modified_score: float
    delta_score: float
    rank_change: int
    original_contradiction: float
    modified_contradiction: float


class CfResult(BaseModel):
    analysis_id: str
    case_id: Optional[str] = None
    engine: str = "phase3-rca"
    original: list[RankRow]
    modified: list[RankRow]
    deltas: list[CfDelta]
    weights: dict[str, float]
    penalty_weight: float
    disabled_refs: list[str]
    linked_refs: list[str] = Field(default_factory=list, description="Records excluded because they share a source with a disabled record")
    unknown_refs: list[str]
    leader_changed: bool
    original_matches_stored: bool
    pool: list[PoolItem]


class CfScenario(BaseDocument):
    id: str
    case_id: Optional[str] = None
    analysis_id: str
    name: str
    disabled_refs: list[str]
    weights: dict[str, float]
    penalty_weight: float
    result: CfResult
    created_at: datetime


class ReviewRequest(BaseModel):
    analysis_id: str
    role: Literal["investigator", "skeptic"]
    mode: Literal["llm", "deterministic"] = "llm"


class ReviewStatement(BaseModel):
    text: str
    type: Literal["verified", "interpretation", "uncertainty"]
    category: Optional[str] = None
    citations: list[str] = Field(default_factory=list)
    hypothesis_refs: list[str] = Field(default_factory=list)
    rejected_citations: list[str] = Field(default_factory=list)


class CitationCheck(BaseModel):
    statements_received: int
    statements_kept: int
    citations_checked: int
    citations_valid: int
    rejected_citations: list[str]
    dropped: list[str] = Field(default_factory=list)
    downgraded: list[str] = Field(default_factory=list)


class InvestigatorReview(BaseDocument):
    id: str
    analysis_id: str
    case_id: Optional[str] = None
    role: Literal["investigator", "skeptic"]
    target_hypothesis_id: Optional[str] = None
    headline: str
    statements: list[ReviewStatement]
    validation: CitationCheck
    generator: Literal["llm", "deterministic_fallback"]
    model: Optional[str] = None
    fallback_reason: Optional[str] = None
    affects_scores: bool = False
    analysis_fingerprint: str
    created_at: datetime
