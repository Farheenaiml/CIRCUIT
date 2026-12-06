"""Deterministic evidence-based hypothesis ranking (Phase 3). Rules and weights are fixed and documented; no model judges causation."""
import math
import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

WEIGHTS = {"temporal": 0.20, "sensor": 0.30, "maintenance": 0.20, "rules": 0.30}
PENALTY_WEIGHT = 0.6
CONTRA_STRENGTH = {"seeded_link": 0.35, "engineering_rule": 0.30, "sensor_rule": 0.25}
PARAMS = dict(tau_days=14.0, lookback_days=90.0, post_trip_hours=168.0, post_trip_weight=0.8, undated_weight=0.5,
              maintenance_similarity_saturation=0.30, retrieval_min_similarity=0.05, shift_z=3.0, top_k_temporal=3)
assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9

WEIGHT_DOCS = {
    "temporal": "Sum of the top-3 supporting citations' temporal weights divided by 3 (fewer than 3 supports score lower). exp(-days_before_trip/14) up to 90 days before; 0.8 within 7 days after (post-trip findings); 0.5 if undated.",
    "sensor": "Share of the failure mode's expected symptom channels (missing channels count as not observed) that were flagged in a pre-trip anomaly interval AND moved in the expected direction.",
    "maintenance": "Best TF-IDF cosine similarity between the hypothesis and a non-contradicting maintenance/inspection record inside the time window, saturating at 0.30.",
    "rules": "Share of evaluable engineering rule checks passed: expected direction of each symptom (peak sustained 5-point rolling-median robust shift |z| >= 3 inside the pre-trip fault window), onset order, and absence of corroboration where the mode requires it.",
    "contradiction": "C = 1 - prod(1 - s_i) over contradicting citations (seeded link 0.35, maintenance rule 0.30, sensor rule 0.25). Final = base x (1 - 0.6 x C).",
}

ROLE_PATTERNS = [("oil_pressure", r"oil|lube"), ("vibration", r"vib"), ("current", r"current|amp"), ("temperature", r"temp"), ("pressure", r"press")]

MODES = [
    dict(code="bearing_degradation", label="Journal bearing degradation", match=r"bearing", component="Journal bearing",
         mechanism="Pad wear raises friction and rotor vibration; heat and load rise follow.",
         query="bearing journal pad wear scoring discoloration vibration friction noise grinding",
         symptoms=[("vibration", "up"), ("temperature", "up"), ("current", "up")], leads=[("vibration", "temperature")], absent=[],
         support_terms=[r"bearing[^.]*(scor|wear|discolou?r|damage)", r"grinding|bearing noise"],
         contradict_terms=[r"no bearing defect", r"bearing[^.]*(replaced|renewed)"]),
    dict(code="lube_viscosity", label="Lubricant viscosity below specification", match=r"lube|lubric|viscosity", component="Lubrication system",
         mechanism="Thin oil reduces film thickness and header pressure, increasing bearing friction.",
         query="lube oil viscosity substitute batch vg grade oil pressure film sample",
         symptoms=[("oil_pressure", "down"), ("vibration", "up"), ("temperature", "up")], leads=[("oil_pressure", "temperature")], absent=[],
         support_terms=[r"substitut", r"low viscosity", r"vg ?32"], contradict_terms=[r"oil analysis normal", r"viscosity (within|in) spec"]),
    dict(code="inlet_restriction", label="Suction inlet restriction", match=r"filter|inlet|suction", component="Inlet filter",
         mechanism="A restricted inlet raises compression ratio, discharge pressure and temperature.",
         query="suction inlet filter restriction clogged differential pressure compression ratio",
         symptoms=[("temperature", "up"), ("pressure", "up"), ("current", "up")], leads=[], absent=[],
         support_terms=[r"(high|rising) differential pressure", r"clogg|blocked"], contradict_terms=[r"(filter|cartridge)s?[^.]*replaced"]),
    dict(code="sensor_drift", label="Temperature transmitter drift", match=r"sensor|transmitter|drift|instrument", component="Temperature transmitter",
         mechanism="Transmitter drift reports a temperature rise that other channels do not corroborate.",
         query="temperature transmitter sensor drift calibration false trip instrument",
         symptoms=[("temperature", "up")], leads=[], absent=["current", "vibration"],
         support_terms=[r"calibration (error|fail|drift)", r"transmitter fault"], contradict_terms=[r"calibrat(ed|ion) (ok|pass)"]),
]


def mode_for(text: str) -> Optional[dict]:
    t = text.lower()
    return next((m for m in MODES if re.search(m["match"], t)), None)


def resolve_roles(sensors: list[str]) -> dict[str, str]:
    roles: dict[str, str] = {}
    for s in sensors:
        role = next((r for r, p in ROLE_PATTERNS if re.search(p, s.lower())), None)
        if role and role not in roles:
            roles[role] = s
    return roles


@dataclass
class Doc:
    ref_type: str
    ref_id: str
    text: str
    at: Optional[pd.Timestamp]
    kind: str
    source_id: Optional[str] = None
    source_type: Optional[str] = None
    content_hash: Optional[str] = None
    dataset_version_id: Optional[str] = None
    hyp_links: dict[str, str] = field(default_factory=dict)
    retrieved_for_hypotheses: frozenset[str] = frozenset()


@dataclass
class SensorCtx:
    frame: pd.DataFrame
    baseline: tuple[pd.Timestamp, pd.Timestamp]
    window: Optional[tuple[pd.Timestamp, pd.Timestamp]]
    flagged: dict[str, list[str]]
    interval_meta: dict[str, dict]
    label_basis: str
    source: dict
    muted: frozenset = frozenset()

    def shift(self, sensor: str) -> Optional[tuple[float, Optional[pd.Timestamp], pd.Timestamp]]:
        if self.window is None or sensor not in self.frame:
            return None
        b = self.frame.loc[self.baseline[0]:self.baseline[1], sensor].dropna()
        w = self.frame.loc[self.window[0]:self.window[1], sensor].dropna()
        if len(b) < 5 or len(w) < 3:
            return None
        med = float(b.median())
        scale = float((b - med).abs().median() * 1.4826) or float(b.std()) or abs(med) * 0.01
        if not scale:
            return None
        roll = ((w - med) / scale).rolling(5, min_periods=3).median().dropna()
        if roll.empty:
            return None
        hi, lo = float(roll.max()), float(roll.min())
        z = hi if abs(hi) >= abs(lo) else lo
        hits = roll[roll * (1 if z >= 0 else -1) >= PARAMS["shift_z"]]
        peak = roll.idxmax() if z >= 0 else roll.idxmin()
        return z, (hits.index[0] if len(hits) else None), peak


def temporal_weight(at: Optional[pd.Timestamp], ref: pd.Timestamp) -> float:
    if at is None:
        return PARAMS["undated_weight"]
    dt_h = (ref - at).total_seconds() / 3600
    if dt_h >= 0:
        return 0.0 if dt_h > PARAMS["lookback_days"] * 24 else math.exp(-dt_h / 24 / PARAMS["tau_days"])
    return PARAMS["post_trip_weight"] if -dt_h <= PARAMS["post_trip_hours"] else 0.0


def tfidf_matrix(docs: list[Doc], queries: list[str]) -> np.ndarray:
    if not docs or not queries:
        return np.zeros((len(queries), len(docs)))
    vec = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b[a-zA-Z][a-zA-Z0-9]+\b")
    m = vec.fit_transform([d.text for d in docs] + queries)
    return cosine_similarity(m[len(docs):], m[:len(docs)])


def _cit(d: Doc, pol: str, basis: str, reason: str, sim: float, tw: float) -> dict:
    return dict(ref_type=d.ref_type, ref_id=d.ref_id, polarity=pol, basis=basis, reason=reason, source_id=d.source_id,
                source_type=d.source_type, observed_at=d.at, dataset_version_id=d.dataset_version_id, content_hash=d.content_hash,
                kind=d.kind, similarity=round(sim, 4), temporal_weight=round(tw, 4),
                strength=CONTRA_STRENGTH.get(basis) if pol == "contradicts" else None)


def _doc_citations(h: dict, mode: Optional[dict], docs: list[Doc], sims: np.ndarray, ref: pd.Timestamp,
                   excluded: frozenset = frozenset()) -> tuple[list[dict], tuple[float, Optional[str]]]:
    cits, seen = [], set()
    best_m: tuple[float, Optional[str]] = (0.0, None)
    for j, d in enumerate(docs):
        if d.ref_id in excluded:
            continue
        sim, tw = float(sims[j]), temporal_weight(d.at, ref)
        key = d.source_id or d.ref_id
        link = d.hyp_links.get(h["id"])
        pol = basis = reason = None
        if link:
            pol, basis = ("related" if link == "neutral" else link), "seeded_link"
            reason = f"Seeded evidence link ({link}) recorded on the evidence item."
        elif key in seen:
            continue
        elif mode and tw > 0:
            text = d.text.lower()
            c = next((t for t in mode["contradict_terms"] if re.search(t, text)), None)
            s = next((t for t in mode["support_terms"] if re.search(t, text)), None)
            if c:
                pol, basis, reason = "contradicts", "engineering_rule", f"Text matches contradiction rule /{c}/ for {mode['label'].lower()}."
            elif s:
                pol, basis, reason = "supports", "engineering_rule", f"Text matches symptom rule /{s}/ for {mode['label'].lower()}."
        if pol is None and tw > 0 and sim >= PARAMS["retrieval_min_similarity"]:
            pol, basis, reason = "related", "retrieval", f"Retrieved by TF-IDF similarity {sim:.2f}; not classified as support or contradiction."
        elif pol is None and tw > 0 and h["id"] in d.retrieved_for_hypotheses:
            pol, basis, reason = "related", "retrieval", "Retrieved by semantic/hybrid ranking; not classified as support or contradiction."
        if pol is None:
            continue
        seen.update({key, d.ref_id})
        cits.append(_cit(d, pol, basis, reason, sim, tw))
        is_maint = d.ref_type == "maintenance_event" or d.kind in ("maintenance_record", "inspection_finding")
        if is_maint and pol != "contradicts" and tw > 0 and sim > best_m[0]:
            best_m = (sim, d.ref_id)
    return cits, best_m


def _sensor_ref(ctx: SensorCtx, sensor: str, ref: pd.Timestamp, pol: str, basis: str, reason: str, peak: Optional[pd.Timestamp] = None) -> dict:
    ids = ctx.flagged.get(sensor, [])
    if peak is not None:
        ids = sorted(ids, key=lambda i: not (ctx.interval_meta[i]["start"] <= peak <= ctx.interval_meta[i]["end"]))
    if ids:
        meta = ctx.interval_meta[ids[0]]
        return dict(ref_type="anomaly_interval", ref_id=ids[0], polarity=pol, basis=basis, reason=reason, source_id=ctx.source["ref_id"], locator=sensor,
                    source_type="sensor_series", observed_at=meta["start"], dataset_version_id=meta["dataset_version_id"],
                    content_hash=meta["hash"], kind="sensor_anomaly", similarity=None, temporal_weight=round(temporal_weight(meta["end"], ref), 4),
                    strength=CONTRA_STRENGTH["sensor_rule"] if pol == "contradicts" else None)
    s = ctx.source
    return dict(ref_type=s["ref_type"], ref_id=s["ref_id"], polarity=pol, basis=basis, reason=reason, source_id=s["ref_id"], locator=sensor, source_type="sensor_series",
                observed_at=ctx.window[0] if ctx.window else None, dataset_version_id=s["dataset_version_id"], content_hash=s["hash"],
                kind="sensor_anomaly", similarity=None, temporal_weight=None,
                strength=CONTRA_STRENGTH["sensor_rule"] if pol == "contradicts" else None)


def _sensor_checks(mode: dict, ctx: Optional[SensorCtx], roles: dict[str, str], ref: pd.Timestamp) -> tuple[list[dict], list[dict], Optional[float]]:
    cits, checks = [], []
    evaluable = [(r, d) for r, d in mode["symptoms"] if r in roles]
    if ctx is None or not evaluable:
        return cits, [dict(name="symptom sensors", passed=None, detail="No matching sensor channels in this dataset")], None
    shifts = {s: ctx.shift(s) for s in set(roles.values())}
    consistent = 0
    flag_basis = ctx.label_basis
    for role, direction in evaluable:
        s, sh, sign = roles[role], shifts[roles[role]], 1 if direction == "up" else -1
        name = f"{s} expected {direction}"
        if s in ctx.muted:
            checks.append(dict(name=name, passed=None, detail="Excluded in counterfactual"))
            continue
        if sh is None:
            checks.append(dict(name=name, passed=None, detail="Not evaluable (no fault window or too few points)"))
            if ctx.flagged.get(s):
                consistent += 1
                cits.append(_sensor_ref(ctx, s, ref, "supports", flag_basis, f"{s} flagged in a pre-trip interval (statistical flag, not proof of cause)."))
            continue
        z = sh[0]
        if abs(z) < PARAMS["shift_z"]:
            checks.append(dict(name=name, passed=False, detail=f"No significant shift (robust z {z:+.1f})"))
        elif np.sign(z) == sign:
            checks.append(dict(name=name, passed=True, detail=f"Moved {direction} (robust z {z:+.1f})"))
            if ctx.flagged.get(s):
                consistent += 1
                cits.append(_sensor_ref(ctx, s, ref, "supports", flag_basis, f"{s} flagged and moved {direction} (z {z:+.1f}) as this mode predicts. Association only, not proof of cause.", sh[2]))
        else:
            checks.append(dict(name=name, passed=False, detail=f"Moved opposite to expectation (robust z {z:+.1f})"))
            cits.append(_sensor_ref(ctx, s, ref, "contradicts", "sensor_rule", f"Mode predicts {s} {direction}, but it moved the other way (z {z:+.1f}).", sh[2]))
    for a, b in mode["leads"]:
        if a in roles and b in roles and not {roles[a], roles[b]} & ctx.muted:
            oa, ob = (shifts[roles[a]] or (0, None))[1], (shifts[roles[b]] or (0, None))[1]
            if oa is None or ob is None:
                checks.append(dict(name=f"{roles[a]} leads {roles[b]}", passed=None, detail="Onset not detected on both channels"))
            else:
                checks.append(dict(name=f"{roles[a]} leads {roles[b]}", passed=bool(oa <= ob), detail=f"Onsets {oa.isoformat()} vs {ob.isoformat()}"))
    for role in mode["absent"]:
        if role in roles and roles[role] not in ctx.muted:
            s, sh = roles[role], shifts[roles[role]]
            if sh is None:
                checks.append(dict(name=f"{s} uncorroborated", passed=None, detail="Not evaluable"))
            elif abs(sh[0]) >= PARAMS["shift_z"]:
                checks.append(dict(name=f"{s} uncorroborated", passed=False, detail=f"{s} also shifted (z {sh[0]:+.1f}): the change is corroborated"))
                cits.append(_sensor_ref(ctx, s, ref, "contradicts", "sensor_rule", f"{s} shifted too (z {sh[0]:+.1f}), so a single-transmitter fault is less likely.", sh[2]))
            else:
                checks.append(dict(name=f"{s} uncorroborated", passed=True, detail=f"No significant shift (z {sh[0]:+.1f})"))
    return cits, checks, consistent / len(mode["symptoms"])


def score_one(h: dict, docs: list[Doc], sims: np.ndarray, ctx: Optional[SensorCtx], roles: dict[str, str], ref: pd.Timestamp,
              maint_available: bool, library: bool, weights: dict[str, float], pw: float, excluded: frozenset = frozenset()) -> dict:
    mode = h.get("mode") or mode_for(f"{h['title']} {h['component']}")
    cits, (best_sim, best_ref) = _doc_citations(h, mode, docs, sims, ref, excluded)
    checks: list[dict] = []
    s_score = None
    if mode:
        sc, checks, s_score = _sensor_checks(mode, ctx, roles, ref)
        cits += [c for c in sc if c["ref_id"] not in excluded]
    sup = [c for c in cits if c["polarity"] == "supports"]
    con = [c for c in cits if c["polarity"] == "contradicts"]
    tws = sorted((c["temporal_weight"] for c in sup if c["temporal_weight"] is not None), reverse=True)[:PARAMS["top_k_temporal"]]
    evald = [c for c in checks if c["passed"] is not None]
    comp = {
        "temporal": sum(tws) / PARAMS["top_k_temporal"],
        "sensor": s_score or 0.0,
        "maintenance": min(1.0, best_sim / PARAMS["maintenance_similarity_saturation"]),
        "rules": sum(c["passed"] for c in evald) / len(evald) if evald else 0.0,
    }
    contradiction = 1 - float(np.prod([1 - c["strength"] for c in con])) if con else 0.0
    base = sum(weights[k] * v for k, v in comp.items())
    final = base * (1 - pw * contradiction)

    cats = {"sensor" if c["kind"] == "sensor_anomaly" else c["kind"] for c in sup}
    other = cats - {"sensor"}
    if not sup or base == 0:
        conf = "insufficient"
    elif library or not maint_available or not other:
        conf = "limited"
    elif len(other) >= 2 and comp["rules"] >= 0.5:
        conf = "high"
    else:
        conf = "moderate"

    why = []
    if mode:
        n_sym, n_avail = len(mode["symptoms"]), len([r for r, _ in mode["symptoms"] if r in roles])
        why.append(f"Sensor relevance {comp['sensor']:.0%}: share of {n_sym} expected symptom channel(s) flagged and moving as predicted ({n_avail} present in this dataset)." if n_avail else "No sensor channels match this failure mode's symptoms.")
        why.append(f"Engineering rules: {sum(c['passed'] for c in evald)}/{len(evald)} evaluable checks passed." if evald else "No engineering rule check was evaluable.")
    else:
        why.append("No engineering rule exists for this mechanism; scored on retrieved evidence only.")
    why.append(f"Best maintenance-history match {best_ref} (TF-IDF {best_sim:.2f})." if best_ref else "No maintenance or inspection record matched in the time window.")
    why.append(f"{len(sup)} supporting and {len(con)} contradicting citations; contradiction penalty -{pw * contradiction:.0%}.")
    if conf == "limited":
        why.append("Limited confidence: evidence comes from sensor statistics only or maintenance records are missing.")

    dedup = lambda xs: list(dict.fromkeys(c["ref_id"] for c in xs))
    return dict(hypothesis_id=h["id"], title=h["title"], component=h["component"], mechanism=h["mechanism"],
                failure_mode=mode["code"] if mode else None, kind="signature_finding" if library else "seeded_hypothesis",
                prior_score=h.get("prior_score"), score=round(final, 4), confidence=conf,
                breakdown=dict(**{k: round(v, 4) for k, v in comp.items()}, contradiction=round(contradiction, 4), base=round(base, 4),
                               penalty_factor=round(1 - pw * contradiction, 4), final=round(final, 4), maintenance_ref=best_ref),
                supporting_evidence_ids=dedup(sup), contradicting_evidence_ids=dedup(con), citations=cits, rule_checks=checks, why=why)


def explain_order(ranked: list[dict], weights: dict[str, float] = WEIGHTS) -> list[str]:
    out = []
    for a, b in zip(ranked, ranked[1:]):
        diffs = {k: weights[k] * (a["breakdown"][k] - b["breakdown"][k]) for k in weights}
        diffs["fewer contradictions"] = b["breakdown"]["base"] * (1 - b["breakdown"]["penalty_factor"]) - a["breakdown"]["base"] * (1 - a["breakdown"]["penalty_factor"])
        k, v = max(diffs.items(), key=lambda kv: kv[1])
        out.append(f"#{a['rank']} {a['title']} ({a['score']:.2f}) ranks above #{b['rank']} {b['title']} ({b['score']:.2f}): "
                   f"largest advantage is {k} (+{v:.2f}).")
    return out


def normalize_weights(w: Optional[dict[str, float]]) -> dict[str, float]:
    if not w:
        return dict(WEIGHTS)
    vals = {k: max(0.0, float(w.get(k, WEIGHTS[k]))) for k in WEIGHTS}
    total = sum(vals.values())
    return {k: v / total for k, v in vals.items()} if total > 0 else dict(WEIGHTS)


def rank(hyps: list[dict], docs: list[Doc], ctx: Optional[SensorCtx], sensors: list[str], ref: pd.Timestamp, library: bool = False,
         weights: Optional[dict[str, float]] = None, penalty_weight: Optional[float] = None, excluded: frozenset = frozenset()) -> dict:
    weights = normalize_weights(weights)
    pw = PENALTY_WEIGHT if penalty_weight is None else min(1.0, max(0.0, penalty_weight))
    roles = resolve_roles(sensors)
    queries = []
    for h in hyps:
        mode = h.get("mode") or mode_for(f"{h['title']} {h['component']}")
        queries.append(f"{h['title']} {h['component']} {h['mechanism']} {mode['query'] if mode else ''}")
    sims = tfidf_matrix(docs, queries)
    maint_available = any((d.ref_type == "maintenance_event" or d.kind in ("maintenance_record", "inspection_finding")) and d.ref_id not in excluded for d in docs)
    scored = [score_one(h, docs, sims[i], ctx, roles, ref, maint_available, library, weights, pw, excluded) for i, h in enumerate(hyps)]
    scored.sort(key=lambda r: (-r["score"], r["hypothesis_id"]))
    for i, r in enumerate(scored, start=1):
        r["rank"] = i
    return dict(hypotheses=scored, summary=explain_order(scored, weights), roles=roles, maintenance_available=maint_available,
                weights=weights, penalty_weight=pw)


def retrieve(docs: list[Doc], query: str, ref: pd.Timestamp, limit: int = 10) -> list[dict]:
    sims = tfidf_matrix(docs, [query])[0] if docs else []
    rows = [dict(ref_type=d.ref_type, ref_id=d.ref_id, similarity=round(float(sims[j]), 4), temporal_weight=round(temporal_weight(d.at, ref), 4),
                 observed_at=d.at, source_id=d.source_id, source_type=d.source_type, content_hash=d.content_hash,
                 dataset_version_id=d.dataset_version_id, kind=d.kind, excerpt=d.text[:240]) for j, d in enumerate(docs)]
    rows = [r for r in rows if r["similarity"] > 0]
    rows.sort(key=lambda r: (-(r["similarity"] * (0.5 + 0.5 * r["temporal_weight"])), r["ref_id"]))
    return rows[:limit]
