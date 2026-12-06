"""Phase 4 targeted API checks. Usage: python tests/phase4_api_check.py <BASE_URL>. Prints IDs it created for cleanup."""
raise SystemExit(
    "Refusing to run the legacy API check: it writes scenarios, reviews, and RCA analyses to an "
    "arbitrary backend. Use the isolated SQLite pytest suite instead."
)

import json, sys, urllib.request

API = sys.argv[1] + "/api"
CASE = "INV-2026-0142"
created = {"scenarios": [], "reviews": [], "rca": []}
fails = []


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={"User-Agent": "circuit-test/1.0", "Content-Type": "application/json"})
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


a = call("GET", f"/rca/analyses?case_id={CASE}")[1]["items"][0]
aid = a["id"]
stored = {h["hypothesis_id"]: h["score"] for h in a["hypotheses"]}
ev = lambda body: call("POST", "/counterfactual/evaluate", {"analysis_id": aid, **body})[1]
sc = lambda r, hid: next(x for x in r["deltas"] if x["hypothesis_id"] == hid)

r0 = ev({})
check("no-op scenario matches stored ranking", r0["original_matches_stored"] and all(abs(d["delta_score"]) < 1e-9 for d in r0["deltas"]))
leader = r0["original"][0]["hypothesis_id"]
second = r0["original"][1]
contra = second["contradicting_evidence_ids"][0]
r1 = ev({"disabled_refs": [contra]})
d = sc(r1, second["hypothesis_id"])
check("disabling a contradiction lowers penalty and raises score", d["modified_contradiction"] < d["original_contradiction"] and d["delta_score"] > 0, f"{contra} {d}")
touched = {contra, *r1["linked_refs"]}
cites_of = {h["hypothesis_id"]: {c["ref_id"] for c in h["citations"]} for h in a["hypotheses"]}
unrelated = [x for x in r1["deltas"] if not (cites_of[x["hypothesis_id"]] & touched)]
check("hypotheses not citing it (or its linked source) are unchanged", all(abs(x["delta_score"]) < 1e-9 for x in unrelated), [(x["hypothesis_id"], x["delta_score"]) for x in unrelated])
lead_sup = [i for i in r0["original"][0]["supporting_evidence_ids"] if i.startswith(("EV-", "MR-"))]
r2 = ev({"disabled_refs": lead_sup})
check("removing leader's supporting evidence lowers its score", sc(r2, leader)["delta_score"] < 0, sc(r2, leader))
r3 = ev({"weights": {"temporal": 0, "sensor": 2, "maintenance": 0, "rules": 0}})
check("weights normalised", abs(sum(r3["weights"].values()) - 1) < 1e-6 and r3["weights"]["sensor"] == 1.0, r3["weights"])
check("weight change changes scores", any(abs(x["delta_score"]) > 1e-4 for x in r3["deltas"]))
r4 = ev({"penalty_weight": 0})
check("penalty 0 -> score equals base", all(abs(h["score"] - h["breakdown"]["base"]) < 1e-3 for h in r4["modified"]))
check("unknown ids reported, not used", ev({"disabled_refs": ["EV-NOPE"]})["unknown_refs"] == ["EV-NOPE"])

st, s = call("POST", "/counterfactual/scenarios", {"analysis_id": aid, "name": "TEST_scenario", "disabled_refs": [contra], "weights": {"temporal": 0.1, "sensor": 0.4, "maintenance": 0.2, "rules": 0.3}, "penalty_weight": 0.5})
created["scenarios"].append(s["id"])
check("scenario saved", st == 201 and s["result"]["disabled_refs"] == [contra])
got = call("GET", f"/counterfactual/scenarios/{s['id']}")[1]
check("scenario reloads with identical settings and result", got["disabled_refs"] == s["disabled_refs"] and got["weights"] == s["weights"] and got["result"]["modified"] == s["result"]["modified"])
check("scenario listed", any(x["id"] == s["id"] for x in call("GET", f"/counterfactual/scenarios?case_id={CASE}")[1]["items"]))
check("archive is soft and hides it", call("DELETE", f"/counterfactual/scenarios/{s['id']}")[0] == 204 and not any(x["id"] == s["id"] for x in call("GET", f"/counterfactual/scenarios?case_id={CASE}")[1]["items"]))

after = {h["hypothesis_id"]: h["score"] for h in call("GET", f"/rca/analyses/{aid}")[1]["hypotheses"]}
check("stored RCA scores untouched by counterfactuals", after == stored)

allowed = {c["ref_id"] for h in a["hypotheses"] for c in h["citations"]}
for role, mode in (("investigator", "llm"), ("skeptic", "llm"), ("skeptic", "deterministic")):
    st, rv = call("POST", "/agents/reviews", {"analysis_id": aid, "role": role, "mode": mode})
    created["reviews"].append(rv.get("id"))
    cites = {c for s_ in rv["statements"] for c in s_["citations"]}
    unresolved = [c for c in cites if call("GET", f"/rca/records/{c}")[0] != 200]
    check(f"{role}/{mode}: citations valid & resolve", st == 201 and cites <= allowed and not unresolved, f"gen={rv['generator']} kept={rv['validation']['statements_kept']} cites={len(cites)} rejected={rv['validation']['rejected_citations']}")
    check(f"{role}/{mode}: claims typed, factual ones cited", all(s_["type"] == "uncertainty" or s_["citations"] for s_ in rv["statements"]) and len(rv["statements"]) > 0)
    check(f"{role}/{mode}: does not affect scores", rv["affects_scores"] is False)
    if role == "skeptic":
        cats = {s_["category"] for s_ in rv["statements"]}
        check(f"skeptic/{mode}: objections cover alternatives and missing info", {"alternative", "missing_information"} <= cats, cats)
        print("   headline:", rv["headline"])
        for s_ in rv["statements"]:
            print("   -", s_["type"], s_["category"], s_["citations"], s_["text"][:140])

after2 = {h["hypothesis_id"]: h["score"] for h in call("GET", f"/rca/analyses/{aid}")[1]["hypotheses"]}
check("stored RCA scores untouched by reviews", after2 == stored)
st, n = call("POST", "/rca/analyses", {"case_id": CASE})
created["rca"].append(n["id"])
check("Phase 3 ranking still reproduces", st == 201 and {h["hypothesis_id"]: h["score"] for h in n["hypotheses"]} == stored)
print("CREATED", json.dumps(created))
print("FAILS", fails)
