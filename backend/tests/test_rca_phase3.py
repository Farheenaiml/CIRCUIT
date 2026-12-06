"""Focused Phase 3 tests for the pure RCA ranking engine (no database writes)."""
import numpy as np
import pandas as pd
import pytest

from app.analytics import rca

TRIP = pd.Timestamp("2026-01-10T12:00:00Z")


def _frame():
    idx = pd.date_range(TRIP - pd.Timedelta(hours=60), TRIP, freq="10min", tz="UTC")
    rng = np.random.default_rng(7)
    n = len(idx)
    ramp = np.clip((np.arange(n) - n * 0.6) / (n * 0.4), 0, 1)
    return pd.DataFrame({
        "vibration": 2.4 + 0.1 * rng.standard_normal(n) + 4 * ramp,
        "temp": 92 + 0.8 * rng.standard_normal(n) + 12 * ramp,
        "oil_pressure": 3.1 + 0.03 * rng.standard_normal(n) - 0.5 * ramp,
        "discharge_pressure": 8.2 + 0.05 * rng.standard_normal(n) - 0.4 * ramp,
        "motor_current": 182 + 1.5 * rng.standard_normal(n) + 10 * ramp,
    }, index=idx)


def _ctx(frame):
    start = frame.index[int(len(frame) * 0.6)]
    meta = {"IV-1": dict(start=start, end=TRIP, hash="sha256:iv1", dataset_version_id="DV-1")}
    return rca.SensorCtx(frame=frame, baseline=(frame.index[0], frame.index[int(len(frame) * 0.4)]), window=(start, TRIP),
                         flagged={s: ["IV-1"] for s in frame.columns}, interval_meta=meta, label_basis="detector_flag",
                         source=dict(ref_type="detection_run", ref_id="RUN-1", dataset_version_id="DV-1", hash="sha256:run"))


HYPS = [
    dict(id="H-BRG", title="Journal bearing degradation", component="NDE bearing", mechanism="Pad wear"),
    dict(id="H-LUB", title="Lube oil viscosity low", component="Lubrication system", mechanism="Thin oil"),
    dict(id="H-FLT", title="Suction inlet filter restriction", component="Inlet filter", mechanism="Clogged inlet"),
    dict(id="H-TT", title="Temperature transmitter drift", component="TT transmitter", mechanism="Sensor drift"),
]


def _mr(ref_id, text, days_before=5):
    return rca.Doc(ref_type="maintenance_event", ref_id=ref_id, text=text, at=TRIP - pd.Timedelta(days=days_before),
                   kind="maintenance_record", source_id=ref_id, source_type="maintenance_event", content_hash=f"sha256:{ref_id}")


def _score(res, hid):
    return next(h for h in res["hypotheses"] if h["hypothesis_id"] == hid)


def run(docs):
    f = _frame()
    return rca.rank(HYPS, docs, _ctx(f), list(f.columns), TRIP)


def test_weights_normalized():
    assert sum(rca.WEIGHTS.values()) == pytest.approx(1.0)


def test_deterministic():
    docs = [_mr("MR-1", "lubrication oil change using substitute batch VG 32")]
    a, b = run(docs), run(docs)
    assert [(h["hypothesis_id"], h["score"]) for h in a["hypotheses"]] == [(h["hypothesis_id"], h["score"]) for h in b["hypotheses"]]


def test_evidence_change_changes_ranking():
    base = run([_mr("MR-1", "routine inspection walkdown")])
    with_oil = run([_mr("MR-1", "routine inspection walkdown"), _mr("MR-2", "lube oil change with substitute oil batch VG 32 viscosity")])
    assert _score(with_oil, "H-LUB")["score"] > _score(base, "H-LUB")["score"]
    assert "MR-2" in _score(with_oil, "H-LUB")["supporting_evidence_ids"]
    assert with_oil["hypotheses"][0]["hypothesis_id"] == "H-LUB"


def test_contradiction_reduces_score():
    clean = run([])
    contra = run([_mr("MR-3", "suction inlet filter cartridges replaced at planned interval")])
    h0, h1 = _score(clean, "H-FLT"), _score(contra, "H-FLT")
    assert "MR-3" in h1["contradicting_evidence_ids"]
    assert h1["breakdown"]["contradiction"] > h0["breakdown"]["contradiction"]
    assert h1["score"] < h0["score"]


def test_sensor_rules_contradict_wrong_direction_and_corroboration():
    res = run([])
    flt = _score(res, "H-FLT")
    assert any(c["basis"] == "sensor_rule" and c["locator"] == "discharge_pressure" for c in flt["citations"] if c["polarity"] == "contradicts")
    tt = _score(res, "H-TT")
    assert any(c["locator"] in ("vibration", "motor_current") for c in tt["citations"] if c["polarity"] == "contradicts")


def test_no_maintenance_means_limited_confidence():
    res = run([])
    assert all(h["confidence"] in ("limited", "insufficient") for h in res["hypotheses"])
    assert res["maintenance_available"] is False


def test_library_mode_is_limited():
    f = _frame()
    hyps = [dict(id=f"FM-{m['code']}", title=m["label"], component=m["component"], mechanism=m["mechanism"], mode=m) for m in rca.MODES]
    res = rca.rank(hyps, [], _ctx(f), list(f.columns), TRIP, library=True)
    assert all(h["kind"] == "signature_finding" and h["confidence"] in ("limited", "insufficient") for h in res["hypotheses"])


def test_citations_only_reference_inputs():
    docs = [_mr("MR-1", "lube oil substitute VG 32"), _mr("MR-2", "filter replaced")]
    known = {"MR-1", "MR-2", "IV-1", "RUN-1"}
    for h in run(docs)["hypotheses"]:
        assert set(h["supporting_evidence_ids"]) | set(h["contradicting_evidence_ids"]) <= known
