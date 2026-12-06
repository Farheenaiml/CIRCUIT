"""Investigator / Skeptic reviews (Phase 4). LLM output is validated against stored records and never changes RCA scores."""
import asyncio
import json
import logging
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter
from emergentintegrations.llm.chat import LlmChat, UserMessage

from app.contracts.common import Page
from app.contracts.rca import RcaAnalysis
from app.contracts.review import CitationCheck, InvestigatorReview, ReviewRequest, ReviewStatement
from app.core.db import Col, get_db
from app.core.errors import NotFound
from app.services.counterfactual import get_analysis
from app.services.rca import LOOKUP

log = logging.getLogger(__name__)
router = APIRouter(prefix="/agents", tags=["ai review agents"])
MODEL = ("anthropic", "claude-sonnet-5-5")
MAX_STATEMENTS = 8

RULES = """Rules:
- Use ONLY the FACTS JSON. Never invent sensor readings, numbers, causes, records or IDs.
- Every statement has type: "verified" (directly stated by the cited records; MUST cite >=1 ID), "interpretation" (your reasoning over cited records; MUST cite >=1 ID) or "uncertainty" (what is unknown, missing or ambiguous; cite IDs if relevant).
- Cite only IDs listed in FACTS.records (evidence IDs). You may also list hypothesis IDs from FACTS.hypotheses in citations when naming a hypothesis. Copy numbers exactly as written in FACTS or omit them.
- Sensor flags and contributions are statistical association, not proof of causation.
- You cannot change scores. Do not recommend score changes.
- Reply with JSON only: {"headline": string, "statements": [{"text": string, "type": string, "category": string, "citations": [string]}]}
- At most 7 statements, each under 45 words."""

PROMPTS = {
    "investigator": "You are the INVESTIGATOR for CIRCUIT, an industrial downtime investigation tool. Explain concisely why the deterministic RCA engine ranked the hypotheses in this order. Categories: ranking, evidence, caveat.\n" + RULES,
    "skeptic": "You are the SKEPTIC for CIRCUIT. Challenge the LEADING hypothesis (FACTS.target) as hard as the evidence allows: use its contradicting records, the strongest alternative hypotheses, and the missing information list. Categories: contradiction, alternative, missing_information. Include at least one statement for each category that the facts allow.\n" + RULES,
}


async def _records(a: RcaAnalysis) -> dict[str, dict]:
    db = get_db()
    ids = {c.ref_id for h in a.hypotheses for c in h.citations}
    out: dict[str, dict] = {}
    for i in sorted(ids):
        for ref_type, col, fld in LOOKUP:
            d = await db[col].find_one({fld: i}, {"_id": 0})
            if d:
                text = d.get("summary") or d.get("description") or ""
                if ref_type == "evidence":
                    text = f"{d.get('title')}: {text} {(d.get('source') or {}).get('excerpt') or ''}".strip()
                elif ref_type == "anomaly_interval":
                    text = f"{d.get('label')} interval ({d.get('phase')}) {d.get('start')} to {d.get('end')}, sensors {', '.join(d.get('affected_sensors') or [d.get('sensor_key') or ''])}"
                elif ref_type == "detection_run":
                    text = f"Detector run {d.get('detector')} on {d.get('dataset_id')} v{d.get('version')}"
                elif ref_type == "dataset_version":
                    text = f"Dataset {d.get('dataset_id')} version {d.get('version')}"
                out[i] = dict(id=i, type=ref_type, kind=d.get("kind") or d.get("event_type"), at=str(d.get("observed_start") or d.get("performed_at") or d.get("start") or ""), text=text[:400])
                break
    return out


def _missing(a: RcaAnalysis) -> list[str]:
    lead = a.hypotheses[0]
    out = [f"Rule check '{r.name}' {'failed' if r.passed is False else 'not evaluable'}: {r.detail}" for r in lead.rule_checks if r.passed is not True]
    if lead.confidence in ("limited", "insufficient"):
        out.append(f"Leader confidence is {lead.confidence}.")
    if not any(c.kind == "inspection_finding" and c.polarity == "supports" for c in lead.citations):
        out.append("No supporting inspection finding is cited for the leader.")
    for h in a.hypotheses[1:]:
        shared = [i for i in lead.supporting_evidence_ids if i in h.supporting_evidence_ids]
        if shared:
            out.append(f"{', '.join(shared)} also support {h.hypothesis_id} ({h.title}), so they do not discriminate between the two.")
    post = [c.ref_id for c in lead.citations if c.polarity == "supports" and c.observed_at and a.reference_time and c.observed_at > a.reference_time]
    if post:
        out.append(f"{', '.join(dict.fromkeys(post))} were observed after the trip; they show the end state, not what preceded it.")
    if not lead.contradicting_evidence_ids:
        out.append("No record contradicts the leader, but absence of contradiction is not confirmation.")
    out += a.warnings
    return out


def _facts(a: RcaAnalysis, records: dict[str, dict]) -> dict:
    hyps = [dict(id=h.hypothesis_id, rank=h.rank, title=h.title, score=h.score, confidence=h.confidence,
                 breakdown={k: getattr(h.breakdown, k) for k in ("temporal", "sensor", "maintenance", "rules", "contradiction")},
                 supporting=h.supporting_evidence_ids, contradicting=h.contradicting_evidence_ids,
                 citations=[dict(id=c.ref_id, polarity=c.polarity, sensor=c.locator, reason=c.reason) for c in h.citations if c.polarity != "related"],
                 why=h.why) for h in a.hypotheses]
    return dict(analysis=a.id, input=a.input_label, anomaly_source=a.anomaly_source, target=a.hypotheses[0].hypothesis_id,
                ranking_summary=a.summary, hypotheses=hyps, missing_information=_missing(a), records=list(records.values()))


def _parse(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise ValueError("model reply had no JSON object")
    return json.loads(m.group(0))


def validate(payload: dict, allowed: set[str], fact_text: str, hyp_ids: frozenset = frozenset(), check_numbers: bool = True,
             resolvable: Optional[set] = None, tampered: Optional[set] = None) -> tuple[list[ReviewStatement], CitationCheck]:
    resolvable = resolvable if resolvable is not None else set(allowed)
    tampered = tampered or set()
    raw = payload.get("statements") or []
    kept, rejected, dropped, downgraded, checked, valid = [], [], [], [], 0, 0
    for s in raw[:MAX_STATEMENTS * 2]:
        text = str(s.get("text") or "").strip()
        typ = s.get("type") if s.get("type") in ("verified", "interpretation", "uncertainty") else "interpretation"
        cits = [str(c).strip() for c in (s.get("citations") or [])]
        hrefs = [c for c in dict.fromkeys(cits) if c in hyp_ids]
        cits = [c for c in cits if c not in hyp_ids]
        good = [c for c in dict.fromkeys(cits) if c in allowed]
        bad = [c for c in cits if c not in allowed]
        checked += len(cits)
        valid += len(good)
        rejected += bad
        numbers = re.findall(r"\d+\.\d+", text)
        unsupported = [n for n in numbers if n not in fact_text and n.rstrip("0").rstrip(".") not in fact_text] if check_numbers else []
        if not text:
            continue
        if typ != "uncertainty" and not good:
            dropped.append(f"No valid citation: {text[:90]}")
            continue
        if unsupported:
            dropped.append(f"Unsupported number(s) {', '.join(unsupported)}: {text[:90]}")
            continue
        # A claim may only be labelled VERIFIED if every cited ID resolves to a stored record
        # and none of those records failed their fingerprint recheck. Otherwise it is an interpretation.
        if typ == "verified":
            unresolved = [c for c in good if c not in resolvable]
            tampered_cited = [c for c in good if c in tampered]
            if unresolved or tampered_cited:
                typ = "interpretation"
                why = "fingerprint mismatch " + ", ".join(tampered_cited) if tampered_cited else "citation not resolvable to stored evidence"
                downgraded.append(f"verified->interpretation ({why}): {text[:80]}")
        kept.append(ReviewStatement(text=text, type=typ, category=s.get("category"), citations=good, hypothesis_refs=hrefs, rejected_citations=bad))
        if len(kept) >= MAX_STATEMENTS:
            break
    return kept, CitationCheck(statements_received=len(raw), statements_kept=len(kept), citations_checked=checked,
                               citations_valid=valid, rejected_citations=sorted(set(rejected)), dropped=dropped, downgraded=downgraded)


def fallback(a: RcaAnalysis, role: str) -> dict:
    hs, lead = a.hypotheses, a.hypotheses[0]
    st = []
    if role == "investigator":
        for h in hs[:3]:
            if h.supporting_evidence_ids:
                st.append(dict(type="verified", category="ranking", citations=h.supporting_evidence_ids[:3],
                               text=f"#{h.rank} {h.title} scored {h.score:.2f} with {len(h.supporting_evidence_ids)} supporting and {len(h.contradicting_evidence_ids)} contradicting citations."))
        for c in [c for c in lead.citations if c.polarity == "supports" and c.ref_type == "evidence"][:2]:
            st.append(dict(type="verified", category="evidence", citations=[c.ref_id], text=f"{c.ref_id} supports the leader: {c.reason}"))
        for line in a.summary[:2]:
            st.append(dict(type="interpretation", category="ranking", citations=lead.supporting_evidence_ids[:2], text=line))
        st.append(dict(type="uncertainty", category="caveat", citations=[], text="Sensor flags show statistical association only; the ranking measures evidence fit, not proven causation."))
        head = f"{lead.title} leads the computed ranking at {lead.score:.2f}."
    else:
        for c in [c for c in lead.citations if c.polarity == "contradicts"][:3]:
            st.append(dict(type="verified", category="contradiction", citations=[c.ref_id], text=f"{c.ref_id}{' (' + c.locator + ')' if c.locator else ''} cuts against the leader: {c.reason}"))
        for h in [h for h in hs[1:] if lead.score - h.score <= 0.25][:2]:
            st.append(dict(type="interpretation", category="alternative", citations=h.supporting_evidence_ids[:3],
                           text=f"{h.title} is within {lead.score - h.score:.2f} of the leader and has its own support, so it is not excluded."))
        for m in _missing(a)[:4]:
            ids = [i for i in re.findall(r"(?:EV|MR|RUN|HYP)-[A-Z0-9-]+", m) if not i.startswith("HYP-")]
            st.append(dict(type="uncertainty", category="missing_information", citations=ids, text=m))
        head = f"Challenging {lead.title}: {len(lead.contradicting_evidence_ids)} contradicting citation(s) on record."
    return {"headline": head, "statements": st}


async def _llm(role: str, facts: dict, session: str) -> dict:
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=session, system_message=PROMPTS[role]).with_model(*MODEL)
    reply = await asyncio.wait_for(chat.send_message(UserMessage(text="FACTS:\n" + json.dumps(facts, default=str))), timeout=120)
    return _parse(reply)


async def _tampered_ids(a: RcaAnalysis) -> set:
    """Recheck evidence fingerprints via the ledger seal; returns evidence IDs that fail verification."""
    if not a.case_id:
        return set()
    from app.services.ledger import _seal, payload_hash
    db = get_db()
    await _seal(a.case_id)
    out = set()
    for r in await db[Col.LEDGER].find({"case_id": a.case_id}, {"_id": 0}).to_list(1000):
        live = await db[Col.EVIDENCE].find_one({"evidence_id": r["evidence_id"]}, {"_id": 0})
        if live is None or payload_hash(live) != r["sealed_payload_hash"]:
            out.add(r["evidence_id"])
    return out


@router.post("/reviews", response_model=InvestigatorReview, status_code=201, summary="Generate an Investigator or Skeptic review of an RCA analysis")
async def create_review(req: ReviewRequest):
    a = await get_analysis(req.analysis_id)
    rid = f"REV-{uuid.uuid4().hex[:8].upper()}"
    records = await _records(a) if a.hypotheses else {}
    if not a.hypotheses:
        payload, gen, reason = {"headline": "No ranked hypotheses to review.", "statements": []}, "deterministic_fallback", "analysis has no hypotheses"
    else:
        facts = _facts(a, records)
        gen, reason = "llm", None
        if req.mode == "deterministic":
            payload, gen, reason = fallback(a, req.role), "deterministic_fallback", "requested deterministic mode"
        else:
            try:
                payload = await _llm(req.role, facts, rid)
            except Exception as e:  # noqa: BLE001
                log.warning("agent LLM failed: %s", type(e).__name__)
                payload, gen, reason = fallback(a, req.role), "deterministic_fallback", f"LLM unavailable ({type(e).__name__})"
    allowed = {c.ref_id for h in a.hypotheses for c in h.citations}
    resolvable = set(records.keys())
    tampered = await _tampered_ids(a) if a.hypotheses else set()
    fact_text = json.dumps(_facts(a, records), default=str) if a.hypotheses else ""
    hyp_ids = frozenset(h.hypothesis_id for h in a.hypotheses)
    statements, check = validate(payload, allowed, fact_text, hyp_ids, gen == "llm", resolvable, tampered)
    if gen == "llm" and not statements and a.hypotheses:
        payload, gen, reason = fallback(a, req.role), "deterministic_fallback", "LLM output failed citation validation"
        statements, check = validate(payload, allowed, fact_text, hyp_ids, False, resolvable, tampered)
    r = InvestigatorReview(id=rid, analysis_id=a.id, case_id=a.case_id, role=req.role, target_hypothesis_id=a.hypotheses[0].hypothesis_id if a.hypotheses else None,
                           headline=str(payload.get("headline") or "")[:240], statements=statements, validation=check, generator=gen,
                           model=f"{MODEL[0]}/{MODEL[1]}" if gen == "llm" else None, fallback_reason=reason,
                           analysis_fingerprint=a.input_fingerprint, created_at=datetime.now(timezone.utc))
    await get_db()[Col.REVIEWS].insert_one(r.to_mongo())
    return r


@router.get("/reviews", response_model=Page[InvestigatorReview], summary="List reviews for an analysis")
async def list_reviews(analysis_id: Optional[str] = None, case_id: Optional[str] = None, role: Optional[str] = None):
    q = {k: v for k, v in (("analysis_id", analysis_id), ("case_id", case_id), ("role", role)) if v}
    items = [InvestigatorReview.from_mongo(d) for d in await get_db()[Col.REVIEWS].find(q).sort("created_at", -1).to_list(20)]
    return Page[InvestigatorReview](items=items, total=len(items))


@router.get("/reviews/{review_id}", response_model=InvestigatorReview, summary="Review detail")
async def get_review(review_id: str):
    r = InvestigatorReview.from_mongo(await get_db()[Col.REVIEWS].find_one({"id": review_id}))
    if not r:
        raise NotFound("review", review_id)
    return r
