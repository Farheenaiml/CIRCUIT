"""Phase 5 Evidence Ledger contracts. An append-only, application-level hash chain over case evidence."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field

VerifyState = Literal["VERIFIED", "MISMATCH", "UNVERIFIABLE"]


class LedgerEntry(BaseModel):
    sequence: int
    evidence_id: str
    title: str
    kind: str
    source_type: Optional[str] = None
    source_id: Optional[str] = None
    timestamp: Optional[str] = None
    dataset_version_id: Optional[str] = None
    provenance_source: Optional[str] = None
    synthetic: bool = True
    # Fingerprints
    stored_fingerprint: Optional[str] = Field(None, description="content_hash stored on the evidence item at seed time")
    sealed_payload_hash: str = Field(..., description="canonical hash of the evidence sealed into the ledger")
    recomputed_payload_hash: Optional[str] = Field(None, description="canonical hash recomputed from the current stored evidence")
    previous_hash: Optional[str] = None
    record_hash: str
    chain_linked: bool = Field(True, description="previous_hash matches the prior entry's record_hash")
    state: VerifyState
    detail: str = ""


class LedgerResponse(BaseModel):
    case_id: str
    sealed_at: Optional[datetime] = None
    entry_count: int
    chain_state: VerifyState
    verified: int
    mismatched: int
    unverifiable: int
    entries: list[LedgerEntry]
    unsealed_evidence_ids: list[str] = Field(default_factory=list)
    note: str
    limitations: list[str]


class LedgerVerification(BaseModel):
    case_id: str
    chain_state: VerifyState
    entry_count: int
    verified: int
    mismatched: int
    unverifiable: int
    broken_links: list[int] = Field(default_factory=list)
    mismatched_evidence_ids: list[str] = Field(default_factory=list)
    unsealed_evidence_ids: list[str] = Field(default_factory=list)
    note: str
