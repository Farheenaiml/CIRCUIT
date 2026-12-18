from datetime import datetime
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field

from app.contracts.assets import Asset, MaintenanceEvent
from app.contracts.common import BaseDocument, Provenance
from app.contracts.evidence import AnomalyInterval, EvidenceItem

CaseStatus = Literal["draft", "open", "in_review", "closed"]


class TimelineEvent(BaseModel):
    at: datetime
    kind: Literal["anomaly", "maintenance", "alarm", "trip", "case", "inspection", "operator"]
    label: str
    ref_id: Optional[str] = None


class Hypothesis(BaseDocument):
    id: str
    case_id: str
    title: str
    component: str
    mechanism: str
    status: Literal["candidate", "supported", "refuted", "open"] = "candidate"
    prior_score: float = Field(ge=0, le=1)
    score_basis: Literal["seeded_prior", "computed", "user_supplied"] = "seeded_prior"
    supporting_evidence_ids: list[str] = Field(default_factory=list)
    contradicting_evidence_ids: list[str] = Field(default_factory=list)
    synthetic: bool = True


class InvestigationCase(BaseDocument):
    id: str
    title: str
    asset_id: str
    status: CaseStatus
    severity: Literal["low", "medium", "high", "critical"]
    opened_at: datetime
    downtime_start: Optional[datetime] = None
    downtime_end: Optional[datetime] = None
    downtime_hours: Optional[float] = None
    summary: str
    owner: str
    dataset_id: Optional[str] = None
    tags: list[str] = Field(default_factory=list)
    timeline: list[TimelineEvent] = Field(default_factory=list)
    synthetic: bool = True
    provenance: Provenance


class CaseSummary(BaseModel):
    id: str
    title: str
    asset_id: str
    asset_name: str
    status: CaseStatus
    severity: str
    opened_at: datetime
    downtime_hours: Optional[float] = None
    hypothesis_count: int
    evidence_count: int
    synthetic: bool


class CaseDetail(BaseModel):
    case: InvestigationCase
    asset: Asset
    hypotheses: list[Hypothesis]
    evidence: list[EvidenceItem]
    anomalies: list[AnomalyInterval]
    maintenance: list[MaintenanceEvent]


class AgentReview(BaseDocument):
    id: str
    case_id: str
    hypothesis_id: str
    agent_role: Literal["prosecutor", "defender", "skeptic", "judge"]
    verdict: Literal["supports", "challenges", "insufficient"]
    rationale: str
    evidence_cited: list[str] = Field(default_factory=list)
    model: str
    created_at: datetime


class InvestigationReport(BaseDocument):
    id: str
    case_id: str
    title: str
    status: Literal["draft", "final"]
    format: Literal["pdf", "html", "json"]
    file_path: Optional[str] = None
    sections: list[str] = Field(default_factory=list)
    verification_status: Literal["verified", "unverified", "failed"] = "unverified"
    verification_details: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
