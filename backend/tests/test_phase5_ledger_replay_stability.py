"""Phase 5 pytest regression: Evidence Ledger, Incident Replay, Rank Stability, AI citation downgrade, CF linked refs.

Direct Mongo tampering always uses a fresh AsyncIOMotorClient per asyncio.run and restores the exact
original document (replace_one) in a finally block, leaving the ledger VERIFIED.
"""
import pytest

pytest.skip(
    "Retired live-service regression suite; use isolated SQLite tests instead.",
    allow_module_level=True,
)

import asyncio
import copy
import os
import sys

import pytest
import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv  # noqa: E402

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("REACT_APP_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
CASE = "INV-2026-0142"
MONGO_URL = os.environ["MONGO_URL"]
DB_NAME = os.environ["DB_NAME"]


def _mongo(coro_fn):
    from motor.motor_asyncio import AsyncIOMotorClient

    async def run():
        cli = AsyncIOMotorClient(MONGO_URL)
        try:
            return await coro_fn(cli[DB_NAME])
        finally:
            cli.close()
    return asyncio.run(run())


def _get_ev(eid):
    return _mongo(lambda db: db["evidence_items"].find_one({"evidence_id": eid}))


def _replace_ev(doc):
    return _mongo(lambda db: db["evidence_items"].replace_one({"_id": doc["_id"]}, doc))


@pytest.fixture(scope="module")
def s():
    x = requests.Session()
    x.headers.update({"Content-Type": "application/json"})
    return x


@pytest.fixture(scope="module")
def analysis_id(s):
    r = s.get(f"{API}/rca/analyses", params={"case_id": CASE})
    assert r.status_code == 200
    items = r.json()["items"]
    assert items
    return items[0]["id"]


@pytest.fixture
def tampered_ev001():
    """Tamper EV-0142-001 summary, yield, then restore exact original doc."""
    orig = _get_ev("EV-0142-001")
    assert orig is not None, "evidence collection name may differ"
    bad = copy.deepcopy(orig)
    bad["summary"] = "TEST_TAMPERED"
    _replace_ev(bad)
    try:
        yield orig
    finally:
        _replace_ev(orig)


# ── Ledger ──
class TestLedger:
    def test_ledger_chain(self, s):
        r = s.get(f"{API}/ledger/{CASE}")
        assert r.status_code == 200
        d = r.json()
        assert d["entry_count"] == 12 and len(d["entries"]) == 12
        assert d["chain_state"] == "VERIFIED" and d["verified"] == 12
        e = d["entries"]
        assert e[0]["previous_hash"] is None
        for i in range(1, len(e)):
            assert e[i]["previous_hash"] == e[i - 1]["record_hash"]
            assert e[i]["sequence"] == i + 1
        for x in e:
            assert x["sealed_payload_hash"] == x["recomputed_payload_hash"]
            assert x["sealed_payload_hash"].startswith("sha256:")
            assert x["source_type"] and "timestamp" in x and "dataset_version_id" in x and "provenance_source" in x
            assert x["state"] == "VERIFIED" and x["chain_linked"] is True
        assert any("authenticity" in l.lower() for l in d["limitations"])

    def test_ledger_404(self, s):
        assert s.get(f"{API}/ledger/INV-NOPE-0000").status_code == 404

    def test_tamper_detect_and_restore(self, s, tampered_ev001):
        v = s.get(f"{API}/ledger/{CASE}/verify").json()
        assert v["chain_state"] == "MISMATCH"
        assert v["mismatched_evidence_ids"] == ["EV-0142-001"]
        assert v["mismatched"] == 1
        _replace_ev(tampered_ev001)
        v2 = s.get(f"{API}/ledger/{CASE}/verify").json()
        assert v2["chain_state"] == "VERIFIED" and v2["broken_links"] == []

    def test_tamper_not_laundered_by_adding_evidence(self, s, tampered_ev001):
        """Adding a new evidence item must NOT reseal over a tampered record (should stay MISMATCH)."""
        new = {"evidence_id": "EV-0142-TEST", "case_id": CASE, "kind": "operator_note", "title": "TEST_ledger_probe",
               "summary": "TEST_", "source": {"source_type": "operator_log", "source_id": "TEST_SRC"},
               "observed_start": "2026-01-10T00:00:00+00:00", "polarity": "neutral", "hypothesis_ids": [], "synthetic": True}
        _mongo(lambda db: db["evidence_items"].insert_one(new))
        try:
            v = s.get(f"{API}/ledger/{CASE}/verify").json()
            state = v["chain_state"]
        finally:
            _mongo(lambda db: db["evidence_items"].delete_one({"evidence_id": "EV-0142-TEST"}))
        _replace_ev(tampered_ev001)
        s.get(f"{API}/ledger/{CASE}/verify")  # reseal with original set
        assert state == "MISMATCH", f"tamper laundered: chain_state={state} after evidence set changed"

    def test_final_chain_verified(self, s):
        v = s.get(f"{API}/ledger/{CASE}/verify").json()
        assert v["chain_state"] == "VERIFIED" and v["entry_count"] == 12


# ── Replay ──
class TestReplay:
    def test_bundle(self, s):
        d = s.get(f"{API}/replay/{CASE}").json()
        assert len(d["sensors"]["channels"]) == 5
        n = len(d["sensors"]["timestamps"])
        assert n > 0 and all(len(c["values"]) == n for c in d["sensors"]["channels"])
        assert d["has_historical_snapshots"] is False
        assert "RETROSPECTIVE RECOMPUTATION" in d["ranking_disclaimer"]
        assert d["intervals"] and d["events"]
        assert all("available_at" in e for e in d["evidence"])
        insp = [e for e in d["evidence"] if e["kind"] == "inspection_finding"]
        assert insp and all(e["future_only"] for e in insp)
        ats = [e["at"] for e in d["events"]]
        assert ats == sorted(ats)

    def test_time_boundaries_and_monotonic(self, s):
        d = s.get(f"{API}/replay/{CASE}").json()
        import pandas as pd
        trip = pd.Timestamp(d["trip_at"])
        n = len(d["sensors"]["timestamps"])
        pre = s.get(f"{API}/replay/{CASE}/at", params={"t": (trip - pd.Timedelta(hours=12)).isoformat()}).json()
        assert "EV-0142-002" in pre["hidden_future_evidence_ids"]
        assert "EV-0142-002" not in pre["visible_evidence_ids"]
        assert 0 < pre["sensor_cutoff_index"] < n
        far = s.get(f"{API}/replay/{CASE}/at", params={"t": "2030-01-01T00:00:00Z"}).json()
        assert far["hidden_future_evidence_ids"] == [] and len(far["visible_evidence_ids"]) == len(d["evidence"])
        assert far["sensor_cutoff_index"] == n
        # monotonic across many points; no future_only evidence visible before trip
        fut = {e["evidence_id"] for e in d["evidence"] if e["future_only"]}
        prev_ev, prev_cut, prev_evt = set(), 0, 0
        for h in range(-96, 200, 12):
            snap = s.get(f"{API}/replay/{CASE}/at", params={"t": (trip + pd.Timedelta(hours=h)).isoformat()}).json()
            vis = set(snap["visible_evidence_ids"])
            assert prev_ev <= vis and snap["sensor_cutoff_index"] >= prev_cut and snap["visible_event_count"] >= prev_evt
            assert vis.isdisjoint(set(snap["hidden_future_evidence_ids"]))
            if h < 0:
                assert vis.isdisjoint(fut), f"future evidence leaked at T{h}h: {vis & fut}"
            prev_ev, prev_cut, prev_evt = vis, snap["sensor_cutoff_index"], snap["visible_event_count"]

    def test_invalid_t(self, s):
        r = s.get(f"{API}/replay/{CASE}/at", params={"t": "not-a-date"})
        assert r.status_code in (400, 422), f"invalid t returns {r.status_code}"

    def test_missing_t_and_404(self, s):
        assert s.get(f"{API}/replay/{CASE}/at").status_code == 422
        assert s.get(f"{API}/replay/INV-NOPE-0000").status_code == 404


# ── Stability ──
class TestStability:
    def test_deterministic(self, s, analysis_id):
        body = {"analysis_id": analysis_id, "trials": 300, "seed": 1337}
        a = s.post(f"{API}/stability/evaluate", json=body)
        assert a.status_code == 200
        a = a.json()
        b = s.post(f"{API}/stability/evaluate", json=body).json()
        assert a["seed"] == 1337 and a["trials"] == 300 and "weight_jitter" in a["settings"] and "drop_probability" in a["settings"]
        assert "NOT probabilities" in a["label"]
        for f in a["frequencies"]:
            assert 0 <= f["top1_frequency"] <= f["top3_frequency"] <= 1
            assert f["top1_count"] <= f["top3_count"] <= 300
        assert sum(f["top1_count"] for f in a["frequencies"]) == 300
        key = lambda r: [(f["hypothesis_id"], f["top1_count"], f["top3_count"]) for f in r["frequencies"]]
        assert key(a) == key(b) and a["leader_changed_fraction"] == b["leader_changed_fraction"]

    def test_validation(self, s, analysis_id):
        assert s.post(f"{API}/stability/evaluate", json={"analysis_id": analysis_id, "trials": 5}).status_code == 422
        assert s.post(f"{API}/stability/evaluate", json={"analysis_id": analysis_id, "drop_probability": 0.95}).status_code == 422
        assert s.post(f"{API}/stability/evaluate", json={"analysis_id": "RCA-NOPE"}).status_code == 404


# ── AI review downgrade + CF linked refs ──
class TestReviewAndCf:
    def test_deterministic_review_clean(self, s, analysis_id):
        r = s.post(f"{API}/agents/reviews", json={"analysis_id": analysis_id, "role": "investigator", "mode": "deterministic"})
        assert r.status_code == 201
        d = r.json()
        assert d["generator"] == "deterministic_fallback" and d["statements"]
        assert any(x["type"] == "verified" for x in d["statements"])
        for x in d["statements"]:
            if x["type"] != "uncertainty":
                assert x["citations"]

    def test_tampered_citation_downgraded(self, s, analysis_id, tampered_ev001):
        d = s.post(f"{API}/agents/reviews", json={"analysis_id": analysis_id, "role": "investigator", "mode": "deterministic"}).json()
        bad = [x for x in d["statements"] if x["type"] == "verified" and "EV-0142-001" in x["citations"]]
        assert not bad, "verified claim cites tampered evidence"
        assert any("EV-0142-001" in g or "fingerprint" in g for g in d["validation"]["downgraded"]), d["validation"]

    def test_cf_linked_refs(self, s, analysis_id):
        r = s.post(f"{API}/counterfactual/evaluate", json={"analysis_id": analysis_id, "disabled_refs": ["EV-0142-002"]}).json()
        assert r["disabled_refs"] == ["EV-0142-002"]
        assert "EV-0142-005" in r["linked_refs"] and "EV-0142-002" not in r["linked_refs"]
        base = s.post(f"{API}/counterfactual/evaluate", json={"analysis_id": analysis_id, "disabled_refs": []}).json()
        assert base["linked_refs"] == [] and base["original_matches_stored"] is True
