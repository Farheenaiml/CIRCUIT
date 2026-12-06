"""Rank Stability (Phase 5): reproducible perturbation of RCA weights and evidence availability.

Runs N deterministic trials through the *real* Phase 3 scoring engine. Each trial jitters the four
scoring weights and the contradiction penalty, and randomly drops a subset of evidence/intervals,
then re-ranks. We report how often each hypothesis lands Top-1 and Top-3.

These are RANK STABILITY FREQUENCIES - how robust the ordering is to reasonable input wobble - and
are explicitly NOT probabilities that a hypothesis is the true cause.
"""
import random

from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from app.analytics import rca as engine
from app.contracts.rca import RcaRequest
from app.contracts.stability import StabilityFrequency, StabilityRequest, StabilityResult
from app.services.counterfactual import get_analysis
from app.services.rca import gather_inputs, score_inputs

router = APIRouter(prefix="/stability", tags=["rank stability"])

LABEL = "RANK STABILITY FREQUENCIES (robustness of the ordering to input wobble), NOT probabilities of correctness."
FRAGILITY_THRESHOLD = 0.20


def _run_trials(inp: dict, req: StabilityRequest) -> dict:
    base = score_inputs(inp)
    base_order = [h["hypothesis_id"] for h in base["hypotheses"]]
    base_leader = base_order[0] if base_order else None
    titles = {h["hypothesis_id"]: h["title"] for h in base["hypotheses"]}
    base_rank = {h["hypothesis_id"]: h["rank"] for h in base["hypotheses"]}

    # Droppable evidence/interval refs (seeded-link evidence included; the engine re-expands linked records).
    droppable = [d.ref_id for d in inp["docs"]] + list(inp["ctx"].interval_meta.keys())

    top1 = {hid: 0 for hid in base_order}
    top3 = {hid: 0 for hid in base_order}
    leader_changed = 0
    for i in range(req.trials):
        rng = random.Random(req.seed * 100003 + i)
        weights = {k: max(0.0, engine.WEIGHTS[k] * (1 + rng.uniform(-req.weight_jitter, req.weight_jitter))) for k in engine.WEIGHTS}
        penalty = min(1.0, max(0.0, engine.PENALTY_WEIGHT * (1 + rng.uniform(-req.weight_jitter, req.weight_jitter))))
        dropped = frozenset(r for r in droppable if rng.random() < req.drop_probability)
        res = score_inputs(inp, weights, penalty, dropped)
        order = [h["hypothesis_id"] for h in res["hypotheses"]]
        if order:
            if order[0] != base_leader:
                leader_changed += 1
            if order[0] in top1:
                top1[order[0]] += 1
            for hid in order[:3]:
                if hid in top3:
                    top3[hid] += 1
    freqs = [StabilityFrequency(
        hypothesis_id=hid, title=titles.get(hid, hid), base_rank=base_rank.get(hid, 0),
        top1_count=top1[hid], top3_count=top3[hid],
        top1_frequency=round(top1[hid] / req.trials, 4), top3_frequency=round(top3[hid] / req.trials, 4),
    ) for hid in base_order]
    freqs.sort(key=lambda f: (-f.top1_frequency, -f.top3_frequency, f.base_rank))
    return dict(base_order=base_order, base_leader=base_leader, frequencies=freqs,
                leader_changed_fraction=round(leader_changed / req.trials, 4))


@router.post("/evaluate", response_model=StabilityResult, summary="Run reproducible rank-stability perturbations")
async def evaluate(req: StabilityRequest):
    a = await get_analysis(req.analysis_id)
    inp = await gather_inputs(RcaRequest(
        case_id=a.case_id, run_id=a.run_id, dataset_version_id=a.dataset_version_id,
        use_seeded_labels=a.anomaly_source == "seeded_label",
    ))
    out = await run_in_threadpool(_run_trials, inp, req)
    return StabilityResult(
        analysis_id=a.id, case_id=a.case_id, trials=req.trials, seed=req.seed,
        settings={"weight_jitter": req.weight_jitter, "drop_probability": req.drop_probability,
                  "base_weights": engine.WEIGHTS, "base_penalty_weight": engine.PENALTY_WEIGHT,
                  "fragility_threshold": FRAGILITY_THRESHOLD,
                  "engine": "phase3-rca", "rng": "python random.Random(seed*100003 + trial_index)"},
        base_leader=out["base_leader"], base_order=out["base_order"], leader_changed_fraction=out["leader_changed_fraction"],
        fragile=out["leader_changed_fraction"] >= FRAGILITY_THRESHOLD, fragility_threshold=FRAGILITY_THRESHOLD,
        frequencies=out["frequencies"], label=LABEL,
        note=f"Deterministic given the same analysis, trials, seed and settings. A ranking is marked sensitive when the leader changes in at least {FRAGILITY_THRESHOLD:.0%} of tested perturbations. Frequencies describe ordering robustness, not correctness.")
