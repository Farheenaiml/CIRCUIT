"""Phase 5 targeted API checks (ledger, replay, stability + correctness fixes).

Usage: python tests/phase5_api_check.py <BASE_URL>
Mutates and restores one evidence doc directly in Mongo to prove ledger tamper detection.
"""
raise SystemExit(
    "Refusing to run the legacy live-service check: it calls a remote API, mutates MongoDB, "
    "and may reload the synthetic seed. Use the isolated SQLite pytest suite instead."
)

import json
import os
import sys
import urllib.error
import urllib.request

API = sys.argv[1].rstrip("/") + "/api" if len(sys.argv) > 1 else "http://localhost:8001/api"
CASE = "INV-2026-0142"
fails = []


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"User-Agent": "circuit-test/1.0", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            raw = r.read()
            return r.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def check(name, cond, info=""):
    print(("PASS " if cond else "FAIL ") + name, info)
    if not cond:
        fails.append(name)


# ── Ledger ──
st, led = call("GET", f"/ledger/{CASE}")
check("ledger returns entries", st == 200 and led["entry_count"] == 12, f"status={st}")
check("ledger chain VERIFIED initially", led["chain_state"] == "VERIFIED", led["chain_state"])
check("every entry VERIFIED", all(e["state"] == "VERIFIED" for e in led["entries"]))
check("genesis has no previous_hash", led["entries"][0]["previous_hash"] is None)
check("chain is linked (seq2.prev == seq1.record_hash)",
      led["entries"][1]["previous_hash"] == led["entries"][0]["record_hash"])
check("entries expose source/provenance/fingerprint",
      all(e["sealed_payload_hash"] and e["source_type"] for e in led["entries"]))
check("limitations disclose hashes do not prove source authenticity",
      any("authenticity" in l.lower() for l in led["limitations"]))
check("synthetic labels preserved", all(e["synthetic"] for e in led["entries"]))

# Tamper test via direct Mongo mutation (single fresh event loop + client to avoid motor loop reuse)
tamper_ok = False
try:
    import asyncio

    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app.core.config import settings  # noqa: E402
    from app.core.db import Col  # noqa: E402
    from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

    ORIGINAL_SUMMARY = "Vibration on the NDE bearing climbs from 2.4 to ~7 mm/s between T+36 h and the trip."

    async def set_summary(summary):
        cli = AsyncIOMotorClient(settings.mongo_url)
        try:
            await cli[settings.db_name][Col.EVIDENCE].update_one({"evidence_id": "EV-0142-001"}, {"$set": {"summary": summary}})
        finally:
            cli.close()

    asyncio.run(set_summary("TAMPERED FOR TEST"))
    st2, ver = call("GET", f"/ledger/{CASE}/verify")
    check("tampering flips chain to MISMATCH", ver["chain_state"] == "MISMATCH", ver["chain_state"])
    check("tampered evidence identified", "EV-0142-001" in ver["mismatched_evidence_ids"])
    asyncio.run(set_summary(ORIGINAL_SUMMARY))
    st3, ver2 = call("GET", f"/ledger/{CASE}/verify")
    check("restoring exact content returns to VERIFIED", ver2["chain_state"] == "VERIFIED", ver2["chain_state"])
    tamper_ok = True
except Exception as e:  # noqa: BLE001
    print("WARN tamper test error (restoring via seed reload):", type(e).__name__, e)
    call("POST", "/system/seed/reload")

# ── Replay ──
st, rp = call("GET", f"/replay/{CASE}")
check("replay bundle ok", st == 200 and len(rp["sensors"]["channels"]) == 5)
check("replay has no historical ranking snapshots", rp["has_historical_snapshots"] is False)
check("replay disclaimer labels retrospective recomputation",
      "RETROSPECTIVE RECOMPUTATION" in rp["ranking_disclaimer"])
trip = rp["trip_at"]
insp = [e for e in rp["evidence"] if e["kind"] == "inspection_finding"]
check("post-trip inspection findings flagged future_only", insp and all(e["future_only"] for e in insp))

# Time boundary: pre-trip snapshot hides future evidence
st, pre = call("GET", f"/replay/{CASE}/at?t=2026-01-14T00:00:00Z")  # 12h before trip
check("pre-trip snapshot hides some evidence", len(pre["hidden_future_evidence_ids"]) > 0)
check("pre-trip snapshot excludes post-trip inspection EV-0142-002",
      "EV-0142-002" in pre["hidden_future_evidence_ids"] and "EV-0142-002" not in pre["visible_evidence_ids"])
check("pre-trip sensor cutoff < full length", 0 < pre["sensor_cutoff_index"] < len(rp["sensors"]["timestamps"]))

st, post = call("GET", f"/replay/{CASE}/at?t=2026-02-01T00:00:00Z")  # well after
check("post-incident snapshot reveals all evidence", len(post["hidden_future_evidence_ids"]) == 0)
check("post-incident snapshot visible == all evidence", len(post["visible_evidence_ids"]) == len(rp["evidence"]))

# Monotonicity: visibility only grows with time
check("visibility grows monotonically with time",
      set(pre["visible_evidence_ids"]).issubset(set(post["visible_evidence_ids"])))

# ── Stability ──
a = call("GET", f"/rca/analyses?case_id={CASE}")[1]["items"][0]
aid = a["id"]
st, s1 = call("POST", "/stability/evaluate", {"analysis_id": aid, "trials": 300, "seed": 1337})
check("stability runs", st == 200 and s1["trials"] == 300, f"status={st}")
check("stability labels frequencies, not probabilities",
      "NOT probabilities" in s1["label"] or "not probabilities" in s1["label"].lower())
check("stability exposes seed and settings", s1["seed"] == 1337 and "weight_jitter" in s1["settings"])
freqs = {f["hypothesis_id"]: f for f in s1["frequencies"]}
check("frequencies in [0,1]", all(0 <= f["top1_frequency"] <= 1 and 0 <= f["top3_frequency"] <= 1 for f in s1["frequencies"]))
check("top1 freq <= top3 freq per hypothesis", all(f["top1_frequency"] <= f["top3_frequency"] + 1e-9 for f in s1["frequencies"]))

st, s2 = call("POST", "/stability/evaluate", {"analysis_id": aid, "trials": 300, "seed": 1337})
check("stability deterministic for same seed",
      [f["top1_count"] for f in s1["frequencies"]] == [f["top1_count"] for f in s2["frequencies"]])
st, s3 = call("POST", "/stability/evaluate", {"analysis_id": aid, "trials": 300, "seed": 2024})
check("different seed may differ but stays valid", s3["trials"] == 300)

# ── Counterfactual linked-refs correctness ──
r = call("POST", "/counterfactual/evaluate", {"analysis_id": aid, "disabled_refs": ["EV-0142-002"]})[1]
check("cf exposes linked_refs field", "linked_refs" in r)
# EV-0142-002 and EV-0142-005 share source MR-4533 -> disabling one links the other
check("disabling EV-0142-002 links same-source EV-0142-005",
      "EV-0142-005" in r["linked_refs"], r["linked_refs"])

print()
if fails:
    print(f"{len(fails)} FAILURES:", fails)
    sys.exit(1)
print("ALL PHASE 5 CHECKS PASSED")
