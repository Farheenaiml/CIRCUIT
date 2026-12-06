raise SystemExit(
    "Refusing to run the legacy API check: it uploads datasets and writes detector/RCA records to "
    "an arbitrary backend. Use the isolated SQLite pytest suite instead."
)

import json, subprocess, sys, urllib.request
import numpy as np

API = sys.argv[1] + "/api"


def call(method, path, body=None, raw=None, ctype="application/json"):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    headers = {"User-Agent": "circuit-test/1.0", **({"Content-Type": ctype} if data else {})}
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def check_resolves(a):
    ids = {c["ref_id"] for h in a["hypotheses"] for c in h["citations"]}
    ids |= {i for h in a["hypotheses"] for i in h["supporting_evidence_ids"] + h["contradicting_evidence_ids"]}
    bad = []
    for i in sorted(ids):
        st, rec = call("GET", f"/rca/records/{i}")
        if st != 200:
            bad.append((i, st))
        else:
            for h in a["hypotheses"]:
                for c in h["citations"]:
                    if c["ref_id"] == i and c["content_hash"] and c["content_hash"] != rec["content_hash"]:
                        bad.append((i, "hash mismatch", c["content_hash"], rec["content_hash"]))
    return len(ids), bad


for body in ({"case_id": "INV-2026-0142"}, {"case_id": "INV-2026-0142", "use_seeded_labels": True}):
    st, a = call("POST", "/rca/analyses", body)
    n, bad = check_resolves(a)
    print(st, a["id"], a["anomaly_source"], a["input_label"], [(h["hypothesis_id"], h["score"]) for h in a["hypotheses"]], "cited", n, "unresolved", bad)

st, a = call("POST", "/rca/analyses", {"case_id": "INV-2026-0139"})
print("T-104", st, a.get("status"), len(a.get("hypotheses", [])), a.get("warnings"))
print("bad request", call("POST", "/rca/analyses", {})[0], call("POST", "/rca/analyses", {"run_id": "RUN-NOPE"})[0])

rng = np.random.default_rng(1)
n = 400
t0 = 1700000000
rows = ["timestamp,vib,temp,oil_press"]
for i in range(n):
    step = 1 if i >= 300 else 0
    rows.append(f"{t0 + 60 * i},{2 + 0.1 * rng.standard_normal() + 3 * step:.3f},{90 + rng.standard_normal() + 8 * step:.3f},{3 + 0.03 * rng.standard_normal() - 0.4 * step:.3f}")
csv = "\n".join(rows).encode()
boundary = "XBOUND"
form = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"name\"\r\n\r\nTEST_rca_upload\r\n"
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"TEST_rca.csv\"\r\nContent-Type: text/csv\r\n\r\n").encode() + csv + f"\r\n--{boundary}--\r\n".encode()
st, ds = call("POST", "/ingestion/datasets", raw=form, ctype=f"multipart/form-data; boundary={boundary}")
dsid = ds["dataset"]["id"]
st, run = call("POST", "/anomaly/runs", {"dataset_id": dsid})
print("upload", dsid, "run", run["run"]["id"], run["run"]["input_origin"], run["run"]["fault_interval_count"])
st, a = call("POST", "/rca/analyses", {"run_id": run["run"]["id"]})
n_, bad = check_resolves(a)
print("uploaded", st, a["status"], a["input_label"], a["warnings"])
for h in a["hypotheses"]:
    print("  ", h["hypothesis_id"], h["kind"], h["score"], h["confidence"])
print("cited", n_, "unresolved", bad)
print("CLEANUP", dsid, run["run"]["id"], a["id"])
