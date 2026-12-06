from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.contracts.common import BaseDocument

RefType = Literal["evidence", "maintenance_event", "anomaly_interval", "detection_run", "dataset_version"]


class RcaRequest(BaseModel):
    case_id: Optional[str] = None
    run_id: Optional[str] = Field(None, description="Detector run to use. Defaults to the latest run for the case.")
    dataset_version_id: Optional[str] = Field(None, description="Pin a case analysis to a specific stored dataset version.")
    use_seeded_labels: bool = Field(False, description="Use seeded interval labels instead of a detector run.")


class Citation(BaseModel):
    ref_type: RefType
    ref_id: str
    polarity: Literal["supports", "contradicts", "related"]
    basis: Literal["seeded_link", "engineering_rule", "retrieval", "detector_flag", "seeded_label", "sensor_rule"]
    reason: str
    source_id: Optional[str] = None
    locator: Optional[str] = None
    source_type: Optional[str] = None
    observed_at: Optional[datetime] = None
    dataset_version_id: Optional[str] = None
    content_hash: Optional[str] = None
    kind: Optional[str] = None
    similarity: Optional[float] = None
    temporal_weight: Optional[float] = None
    strength: Optional[float] = None


class RuleCheck(BaseModel):
    name: str
    passed: Optional[bool] = None
    detail: str


class ScoreBreakdown(BaseModel):
    temporal: float
    sensor: float
    maintenance: float
    rules: float
    contradiction: float
    base: float
    penalty_factor: float
    final: float
    maintenance_ref: Optional[str] = None


class RankedHypothesis(BaseModel):
    hypothesis_id: str
    rank: int
    title: str
    component: str
    mechanism: str
    failure_mode: Optional[str] = None
    kind: Literal["seeded_hypothesis", "signature_finding"]
    prior_score: Optional[float] = None
    score: float
    confidence: Literal["high", "moderate", "limited", "insufficient"]
    breakdown: ScoreBreakdown
    supporting_evidence_ids: list[str]
    contradicting_evidence_ids: list[str]
    citations: list[Citation]
    rule_checks: list[RuleCheck]
    why: list[str]


class RcaAnalysis(BaseDocument):
    id: str
    case_id: Optional[str] = None
    run_id: Optional[str] = None
    asset_id: Optional[str] = None
    anomaly_source: Literal["computed_detector", "seeded_label"]
    dataset_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    input_origin: str
    input_label: str
    status: Literal["ranked", "limited", "insufficient"]
    reference_time: Optional[datetime] = None
    reference_basis: str
    hypotheses: list[RankedHypothesis]
    summary: list[str]
    warnings: list[str] = Field(default_factory=list)
    sensor_roles: dict[str, str] = Field(default_factory=dict)
    weights: dict[str, float]
    parameters: dict[str, Any]
    retrieval_method: str
    retrieval_mode: Literal["none", "tfidf", "semantic", "hybrid", "tfidf_fallback", "mixed"] = "none"
    retrieval_metrics: dict[str, Any] = Field(default_factory=dict)
    execution_metrics: dict[str, Any] = Field(default_factory=dict)
    input_fingerprint: str
    computed: bool = True
    created_at: datetime


class RetrievalHit(BaseModel):
    ref_type: RefType
    ref_id: str
    similarity: float
    temporal_weight: float
    observed_at: Optional[datetime] = None
    source_id: Optional[str] = None
    source_type: Optional[str] = None
    content_hash: Optional[str] = None
    dataset_version_id: Optional[str] = None
    kind: Optional[str] = None
    excerpt: str
    retrieval_method: Optional[Literal["tfidf", "semantic", "hybrid", "tfidf_fallback"]] = None
    rrf_score: Optional[float] = None
    tfidf_rank: Optional[int] = None
    semantic_rank: Optional[int] = None
    semantic_similarity: Optional[float] = None


class RetrievalResponse(BaseModel):
    items: list[RetrievalHit]
    total: int
    method: str
    methods_used: list[str]
    indexed_documents: int
    latency_ms: float
    warning: Optional[str] = None


class ResolvedRecord(BaseModel):
    ref_id: str
    ref_type: RefType
    content_hash: Optional[str] = None
    record: dict[str, Any]
