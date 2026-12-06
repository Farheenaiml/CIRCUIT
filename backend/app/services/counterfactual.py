"""Counterfactual lab (Phase 4): re-runs the real Phase 3 scoring engine on modified evidence/weights."""
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Response
from starlette.concurrency import run_in_threadpool

from app.analytics import rca as engine
from app.contracts.common import Page
from app.contracts.rca import RcaAnalysis, RcaRequest
from app.contracts.review import CfDelta, CfRequest, CfResult, CfScenario, CfScenarioCreate, PoolItem, RankRow
from app.core.db import Col, get_db
from app.core.errors import AppError, NotFound
from app.services.rca import expand_excluded, gather_inputs, score_inputs

router = APIRouter(prefix="/counterfactual", tags=["counterfactual"])


async def get_analysis(analysis_id: str) -> RcaAnalysis:
    a = RcaAnalysis.from_mongo(await get_db()[Col.RCA].find_one({"id": analysis_id}))
    if not a:
        raise NotFound("rca_analysis", analysis_id)
    return a


def _rows(res: dict) -> list[RankRow]:
    return [RankRow(**{k: h[k] for k in RankRow.model_fields}) for h in res["hypotheses"]]


def _pool(inp: dict, res: dict) -> list[PoolItem]:
    cited: dict[str, list[str]] = {}
    for h in res["hypotheses"]:
        for c in h["citations"]:
            cited.setdefault(c["ref_id"], [])
            if h["hypothesis_id"] not in cited[c["ref_id"]]:
                cited[c["ref_id"]].append(h["hypothesis_id"])
    items = [PoolItem(ref_id=d.ref_id, ref_type=d.ref_type, kind=d.kind, label=d.text[:110], observed_at=d.at, cited_by=cited.get(d.ref_id, []))
             for d in inp["docs"]]
    sensors: dict[str, list[str]] = {}
    for s, ids in inp["ctx"].flagged.items():
        for i in ids:
            sensors.setdefault(i, []).append(s)
    for iid, meta in inp["ctx"].interval_meta.items():
        items.append(PoolItem(ref_id=iid, ref_type="anomaly_interval", kind="sensor_anomaly", observed_at=meta["start"],
                              label=f"Pre-trip anomaly interval: {', '.join(sensors.get(iid, []))}", cited_by=cited.get(iid, [])))
    return items


async def evaluate(req: CfRequest) -> CfResult:
    a = await get_analysis(req.analysis_id)
    inp = await gather_inputs(RcaRequest(
        case_id=a.case_id, run_id=a.run_id, dataset_version_id=a.dataset_version_id,
        use_seeded_labels=a.anomaly_source == "seeded_label",
    ))
    original = await run_in_threadpool(score_inputs, inp)
    known = {d.ref_id for d in inp["docs"]} | set(inp["ctx"].interval_meta)
    unknown = sorted(set(req.disabled_refs) - known)
    if unknown:
        raise AppError(422, "unsupported_evidence_reference", "One or more disabled references are not in this analysis evidence pool.", unknown)
    disabled = sorted(set(req.disabled_refs))
    modified = await run_in_threadpool(score_inputs, inp, req.weights, req.penalty_weight, frozenset(disabled))
    linked = sorted(expand_excluded(inp["docs"], frozenset(disabled)) - set(disabled))
    orig_by = {h["hypothesis_id"]: h for h in original["hypotheses"]}
    deltas = []
    for h in modified["hypotheses"]:
        o = orig_by[h["hypothesis_id"]]
        deltas.append(CfDelta(hypothesis_id=h["hypothesis_id"], title=h["title"], original_rank=o["rank"], modified_rank=h["rank"],
                              original_score=o["score"], modified_score=h["score"], delta_score=round(h["score"] - o["score"], 4),
                              rank_change=o["rank"] - h["rank"], original_contradiction=o["breakdown"]["contradiction"],
                              modified_contradiction=h["breakdown"]["contradiction"]))
    stored = [(h.hypothesis_id, round(h.score, 4)) for h in a.hypotheses]
    lead = lambda r: r["hypotheses"][0]["hypothesis_id"] if r["hypotheses"] else None
    return CfResult(analysis_id=a.id, case_id=a.case_id, original=_rows(original), modified=_rows(modified), deltas=deltas,
                    weights={k: round(v, 4) for k, v in modified["weights"].items()}, penalty_weight=modified["penalty_weight"],
                    disabled_refs=disabled, linked_refs=linked, unknown_refs=[], leader_changed=lead(original) != lead(modified),
                    original_matches_stored=stored == [(h["hypothesis_id"], h["score"]) for h in original["hypotheses"]], pool=_pool(inp, original))


@router.post("/evaluate", response_model=CfResult, summary="Recompute the ranking with evidence disabled and/or new weights")
async def evaluate_route(req: CfRequest):
    return await evaluate(req)


@router.post("/scenarios", response_model=CfScenario, status_code=201, summary="Save a counterfactual scenario")
async def save_scenario(req: CfScenarioCreate):
    res = await evaluate(req)
    s = CfScenario(id=f"CF-{uuid.uuid4().hex[:8].upper()}", case_id=res.case_id, analysis_id=req.analysis_id, name=req.name.strip(),
                   disabled_refs=res.disabled_refs, weights=res.weights, penalty_weight=res.penalty_weight, result=res,
                   created_at=datetime.now(timezone.utc))
    await get_db()[Col.SCENARIOS].insert_one(s.to_mongo())
    return s


@router.get("/scenarios", response_model=Page[CfScenario], summary="List saved scenarios")
async def list_scenarios(case_id: Optional[str] = None, analysis_id: Optional[str] = None):
    q = {k: v for k, v in (("case_id", case_id), ("analysis_id", analysis_id)) if v} | {"archived_at": None}
    items = [CfScenario.from_mongo(d) for d in await get_db()[Col.SCENARIOS].find(q).sort("created_at", -1).to_list(50)]
    return Page[CfScenario](items=items, total=len(items))


@router.get("/scenarios/{scenario_id}", response_model=CfScenario, summary="Load a saved scenario")
async def get_scenario(scenario_id: str):
    s = CfScenario.from_mongo(await get_db()[Col.SCENARIOS].find_one({"id": scenario_id}))
    if not s:
        raise NotFound("scenario", scenario_id)
    return s


@router.delete("/scenarios/{scenario_id}", status_code=204, summary="Archive one saved scenario (soft delete)")
async def delete_scenario(scenario_id: str):
    r = await get_db()[Col.SCENARIOS].update_one({"id": scenario_id, "archived_at": None}, {"$set": {"archived_at": datetime.now(timezone.utc).isoformat()}})
    if not r.matched_count:
        raise NotFound("scenario", scenario_id)
    return Response(status_code=204)


@router.get("/defaults", summary="Default Phase 3 weights")
async def defaults():
    return {"weights": engine.WEIGHTS, "penalty_weight": engine.PENALTY_WEIGHT}
