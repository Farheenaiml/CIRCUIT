"""Evidence Ledger (Phase 5): an append-only, application-level hash chain over a case's evidence.

Each evidence item is sealed into a ledger record carrying a canonical SHA-256 payload hash and
the previous record's hash, forming a chain. Verification recomputes the payload hash from the
current stored evidence and re-walks the chain, surfacing VERIFIED / MISMATCH / UNVERIFIABLE.

Honest limitations (surfaced to the UI): an application-level hash chain detects *modification of
stored evidence* and *re-ordering/removal within the ledger*. It does NOT independently prove the
real-world authenticity of a source, and a privileged actor who can rewrite both the evidence and
the ledger collections could forge a consistent chain. It is a tamper-evidence aid, not a notary.
"""
import hashlib
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter

from app.contracts.ledger import LedgerEntry, LedgerResponse, LedgerVerification
from app.core.db import Col, get_db, transaction
from app.services.investigations import get_case_or_404

router = APIRouter(prefix="/ledger", tags=["evidence ledger"])

LIMITATIONS = [
    "The hash chain detects modification of stored evidence and re-ordering or removal of ledger records.",
    "Hashes do NOT independently prove the real-world authenticity or provenance of a source.",
    "A privileged actor able to rewrite both the evidence and the ledger collections could forge a consistent chain; this is tamper-evidence, not a notary or blockchain.",
    "All sealed evidence is SYNTHETIC demonstration data.",
]


def _sha(obj) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def canonical_payload(doc: dict) -> dict:
    """The evidence fields the ledger seals. Any change to these flips the payload hash."""
    src = doc.get("source") or {}
    return {
        "evidence_id": doc.get("evidence_id"),
        "case_id": doc.get("case_id"),
        "kind": doc.get("kind"),
        "title": doc.get("title"),
        "summary": doc.get("summary"),
        "source": {k: src.get(k) for k in ("source_type", "source_id", "locator", "excerpt")},
        "observed_start": doc.get("observed_start"),
        "observed_end": doc.get("observed_end"),
        "polarity": doc.get("polarity"),
        "contribution": doc.get("contribution"),
        "hypothesis_ids": sorted(doc.get("hypothesis_ids") or []),
    }


def payload_hash(doc: dict) -> str:
    return _sha(canonical_payload(doc))


def record_hash(sequence: int, evidence_id: str, p_hash: str, previous: Optional[str]) -> str:
    return _sha({"sequence": sequence, "evidence_id": evidence_id, "payload_hash": p_hash, "previous_hash": previous})


async def _dataset_version_id(db, source_type: Optional[str], source_id: Optional[str]) -> Optional[str]:
    if source_type == "sensor_series" and source_id:
        v = await db[Col.VERSIONS].find_one({"dataset_id": source_id}, sort=[("version", -1)])
        return v["id"] if v else None
    return None


async def _seal(case_id: str) -> None:
    """Append-only: seal evidence not yet in the chain. Existing records are NEVER rewritten or deleted.

    - New evidence ids append with sequence = last+1 and previous_hash = last record_hash.
    - Evidence later modified keeps its original sealed hash, so verification flips to MISMATCH.
    - Evidence later removed keeps its record, surfacing as UNVERIFIABLE (the chain is not laundered).
    """
    db = get_db()
    async with transaction(db):
        existing = await db[Col.LEDGER].find({"case_id": case_id}, {"_id": 0}).sort("sequence", 1).to_list(5000)
        sealed_ids = {r["evidence_id"] for r in existing}
        ev_docs = await db[Col.EVIDENCE].find({"case_id": case_id}, {"_id": 0}).sort("evidence_id", 1).to_list(1000)
        new_docs = [e for e in ev_docs if e["evidence_id"] not in sealed_ids]
        if not new_docs:
            return
        now = datetime.now(timezone.utc).isoformat()
        seq = existing[-1]["sequence"] if existing else 0
        previous: Optional[str] = existing[-1]["record_hash"] if existing else None
        rows = []
        for e in new_docs:
            seq += 1
            p_hash = payload_hash(e)
            r_hash = record_hash(seq, e["evidence_id"], p_hash, previous)
            src = e.get("source") or {}
            rows.append({
                "id": f"LGR-{case_id}-{seq:03d}",
                "case_id": case_id,
                "sequence": seq,
                "evidence_id": e["evidence_id"],
                "title": e.get("title", ""),
                "kind": e.get("kind", ""),
                "source_type": src.get("source_type"),
                "source_id": src.get("source_id"),
                "timestamp": e.get("observed_start") or e.get("recorded_at"),
                "dataset_version_id": await _dataset_version_id(db, src.get("source_type"), src.get("source_id")),
                "provenance_source": (e.get("provenance") or {}).get("source"),
                "synthetic": bool(e.get("synthetic", True)),
                "stored_fingerprint": e.get("content_hash"),
                "sealed_payload_hash": p_hash,
                "previous_hash": previous,
                "record_hash": r_hash,
                "sealed_at": existing[0]["sealed_at"] if existing else now,
            })
            previous = r_hash
        await db[Col.LEDGER].insert_many(rows, ordered=True)


async def initialize_seeded_ledger() -> None:
    """Seal the SQLite demo seed at startup so ledger GETs remain read-only."""
    db = get_db()
    cases = await db[Col.CASES].find({"synthetic": True}).to_list(500)
    for case in cases:
        await _seal(case["id"])


async def _verify(case_id: str) -> tuple[list[LedgerEntry], Optional[str]]:
    db = get_db()
    records = await db[Col.LEDGER].find({"case_id": case_id}, {"_id": 0}).sort("sequence", 1).to_list(1000)
    entries: list[LedgerEntry] = []
    prev_record_hash: Optional[str] = None
    sealed_at = records[0]["sealed_at"] if records else None
    for expected_sequence, rec in enumerate(records, start=1):
        live = await db[Col.EVIDENCE].find_one({"evidence_id": rec["evidence_id"]}, {"_id": 0})
        previous_matches = rec.get("previous_hash") == prev_record_hash
        record_matches = rec.get("record_hash") == record_hash(
            rec["sequence"], rec["evidence_id"], rec["sealed_payload_hash"], rec.get("previous_hash")
        )
        sequence_matches = rec["sequence"] == expected_sequence
        chain_linked = previous_matches and record_matches and sequence_matches
        recomputed = payload_hash(live) if live else None
        if live is None:
            state, detail = "UNVERIFIABLE", "Sealed evidence is no longer present in the store."
        elif recomputed != rec["sealed_payload_hash"]:
            state, detail = "MISMATCH", "Stored evidence content differs from the sealed fingerprint (modified after sealing)."
        elif not previous_matches:
            state, detail = "MISMATCH", "Chain linkage broken: previous-record hash does not match (record re-ordered or removed)."
        elif not record_matches:
            state, detail = "MISMATCH", "Ledger record hash does not match its stored sequence, evidence ID, payload hash, and previous hash."
        elif not sequence_matches:
            state, detail = "MISMATCH", "Ledger sequence contains a gap or reordering."
        else:
            state, detail = "VERIFIED", "Evidence content, ledger record hash, sequence, and chain linkage match."
        entries.append(LedgerEntry(
            sequence=rec["sequence"], evidence_id=rec["evidence_id"], title=rec.get("title", ""), kind=rec.get("kind", ""),
            source_type=rec.get("source_type"), source_id=rec.get("source_id"), timestamp=rec.get("timestamp"),
            dataset_version_id=rec.get("dataset_version_id"), provenance_source=rec.get("provenance_source"),
            synthetic=bool(rec.get("synthetic", True)), stored_fingerprint=rec.get("stored_fingerprint"),
            sealed_payload_hash=rec["sealed_payload_hash"], recomputed_payload_hash=recomputed,
            previous_hash=rec.get("previous_hash"), record_hash=rec["record_hash"], chain_linked=chain_linked,
            state=state, detail=detail,
        ))
        prev_record_hash = rec["record_hash"]
    return entries, sealed_at


def _chain_state(entries: list[LedgerEntry]) -> str:
    if any(e.state == "MISMATCH" for e in entries):
        return "MISMATCH"
    if any(e.state == "UNVERIFIABLE" for e in entries) or not entries:
        return "UNVERIFIABLE"
    return "VERIFIED"


async def _unsealed_ids(case_id: str, entries: list[LedgerEntry]) -> list[str]:
    sealed = {entry.evidence_id for entry in entries}
    evidence = await get_db()[Col.EVIDENCE].find({"case_id": case_id}, {"_id": 0}).to_list(1000)
    return sorted(item["evidence_id"] for item in evidence if item["evidence_id"] not in sealed)


async def _case_chain_state(case_id: str, entries: list[LedgerEntry]) -> str:
    state = _chain_state(entries)
    if state == "VERIFIED" and await _unsealed_ids(case_id, entries):
        return "UNVERIFIABLE"
    return state


@router.get("/{case_id}", response_model=LedgerResponse, summary="Evidence ledger with live verification")
async def get_ledger(case_id: str):
    await get_case_or_404(case_id)
    entries, sealed_at = await _verify(case_id)
    state = await _case_chain_state(case_id, entries)
    unsealed = await _unsealed_ids(case_id, entries)
    note = ("Append-only hash chain over this case's evidence. Each record seals a canonical SHA-256 of the "
            "evidence and the previous record's hash. Verification recomputes both from current data.")
    return LedgerResponse(
        case_id=case_id, sealed_at=sealed_at, entry_count=len(entries), chain_state=state,
        verified=sum(e.state == "VERIFIED" for e in entries), mismatched=sum(e.state == "MISMATCH" for e in entries),
        unverifiable=sum(e.state == "UNVERIFIABLE" for e in entries), entries=entries,
        unsealed_evidence_ids=unsealed, note=note, limitations=LIMITATIONS)


@router.get("/{case_id}/verify", response_model=LedgerVerification, summary="Re-walk and verify the hash chain")
async def verify_ledger(case_id: str):
    await get_case_or_404(case_id)
    entries, _ = await _verify(case_id)
    return LedgerVerification(
        case_id=case_id, chain_state=await _case_chain_state(case_id, entries), entry_count=len(entries),
        verified=sum(e.state == "VERIFIED" for e in entries), mismatched=sum(e.state == "MISMATCH" for e in entries),
        unverifiable=sum(e.state == "UNVERIFIABLE" for e in entries),
        broken_links=[e.sequence for e in entries if not e.chain_linked],
        mismatched_evidence_ids=[e.evidence_id for e in entries if e.state == "MISMATCH"],
        unsealed_evidence_ids=await _unsealed_ids(case_id, entries),
        note="A VERIFIED chain means stored evidence is unchanged since sealing; it does not prove source authenticity.")


@router.post("/{case_id}/seal", response_model=LedgerResponse, summary="Explicitly append unsealed case evidence")
async def seal_ledger(case_id: str):
    await get_case_or_404(case_id)
    await _seal(case_id)
    entries, sealed_at = await _verify(case_id)
    state = await _case_chain_state(case_id, entries)
    return LedgerResponse(
        case_id=case_id, sealed_at=sealed_at, entry_count=len(entries), chain_state=state,
        verified=sum(e.state == "VERIFIED" for e in entries), mismatched=sum(e.state == "MISMATCH" for e in entries),
        unverifiable=sum(e.state == "UNVERIFIABLE" for e in entries), entries=entries,
        unsealed_evidence_ids=await _unsealed_ids(case_id, entries),
        note="Explicitly appended evidence is verified against the current stored payload and hash chain.",
        limitations=LIMITATIONS,
    )
