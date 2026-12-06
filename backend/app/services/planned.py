"""Service boundaries scheduled for later phases. Each exposes only a status endpoint until implemented."""
from fastapi import APIRouter

from app.contracts.common import ModuleStatus

MODULES: list[ModuleStatus] = [
    ModuleStatus(module="assets", title="Asset registry", phase=1, status="implemented", description="Asset registry, sensor channels, maintenance history.",
                 endpoints=["/api/assets", "/api/assets/{id}", "/api/assets/{id}/series", "/api/assets/{id}/maintenance"]),
    ModuleStatus(module="ingestion", title="Ingestion", phase=1, status="implemented", description="CSV upload, storage, versioning (new versions of uploaded datasets) and quality checks with rollback on failure.",
                 endpoints=["/api/ingestion/datasets"]),
    ModuleStatus(module="preprocessing", title="Preprocessing", phase=2, status="implemented", description="UTC/Unix-epoch timestamp normalisation, numeric coercion, de-duplication, gap interpolation and rolling-median smoothing with a recorded lineage.",
                 endpoints=["/api/ingestion/datasets/{id}/series"]),
    ModuleStatus(module="anomaly", title="Anomaly detection", phase=2, status="implemented", description="Robust Z-score (median/MAD) and Isolation Forest fitted on a chronological pre-trip baseline; shutdown states separated from faults.",
                 endpoints=["/api/anomaly/runs", "/api/anomaly/runs/{id}", "/api/anomaly/intervals"]),
    ModuleStatus(module="log_extraction", title="Log extraction", phase=3, status="planned", description="Structured extraction of events from maintenance logs, alarm journals and operator notes."),
    ModuleStatus(module="retrieval", title="Retrieval", phase=3, status="implemented", description="TF-IDF retrieval over case evidence and asset maintenance records with time-window and asset/case scoping; every hit links to its source ID and content hash.",
                 endpoints=["/api/rca/retrieve", "/api/rca/records/{ref_id}"]),
    ModuleStatus(module="evidence", title="Evidence mapping", phase=4, status="partial", description="Phase 1 serves seeded evidence with content hashes. Automated evidence-to-hypothesis mapping arrives in Phase 4.",
                 endpoints=["/api/evidence", "/api/evidence/{id}"]),
    ModuleStatus(module="knowledge_graph", title="Knowledge graph", phase=4, status="planned", description="Component, failure-mode and symptom graph linking assets to causal mechanisms."),
    ModuleStatus(module="rca_scoring", title="RCA scoring", phase=3, status="implemented", description="Deterministic ranking: temporal, sensor, maintenance-similarity and engineering-rule scores with contradiction penalties; supporting and contradicting citations.",
                 endpoints=["/api/rca/analyses", "/api/rca/analyses/{id}", "/api/rca/method"]),
    ModuleStatus(module="agents", title="AI review agents", phase=4, status="implemented", description="Investigator explains the computed RCA ranking; Skeptic challenges the leader. Every citation is validated against stored records; reviews never change scores.",
                 endpoints=["/api/agents/reviews"]),
    ModuleStatus(module="counterfactual", title="Counterfactual lab", phase=4, status="implemented", description="Disable evidence or adjust weights and recompute the ranking with the real Phase 3 scoring engine; save and reload scenarios.",
                 endpoints=["/api/counterfactual/evaluate", "/api/counterfactual/scenarios"]),
    ModuleStatus(module="stability", title="Rank stability", phase=5, status="implemented", description="Reproducible perturbation of RCA weights and evidence availability through the real scoring engine; reports Top-1/Top-3 ranking frequencies (robustness, not probabilities of correctness).",
                 endpoints=["/api/stability/evaluate"]),
    ModuleStatus(module="replay", title="Incident replay", phase=5, status="implemented", description="Time-synchronised playback of sensor traces, anomaly intervals, maintenance events and evidence; each item gated by the time it became available so no future finding leaks early.",
                 endpoints=["/api/replay/{case_id}", "/api/replay/{case_id}/at"]),
    ModuleStatus(module="ledger", title="Evidence Ledger", phase=5, status="implemented", description="Append-only, application-level SHA-256 hash chain over case evidence with explicit sealing and read-only VERIFIED/MISMATCH/UNVERIFIABLE verification. Tamper-evidence, not a notary.",
                 endpoints=["/api/ledger/{case_id}", "/api/ledger/{case_id}/verify", "/api/ledger/{case_id}/seal"]),
    ModuleStatus(module="benchmark", title="Fault injection lab", phase=8, status="implemented", description="Run reproducible, in-memory synthetic fault scenarios through the production anomaly detectors; source datasets are never modified.",
                 endpoints=["/api/benchmark/status", "/api/benchmark/evaluate"]),
    ModuleStatus(module="reporting", title="Reporting", phase=8, status="implemented", description="Stored JSON investigation exports with source-resolved citations and explicit ledger/citation verification status; PDF export is not implemented.",
                 endpoints=["/api/reports", "/api/reports/{report_id}/download"]),
]

PLANNED_ROUTERS: list[APIRouter] = []
for _m in MODULES:
    if _m.status != "planned":
        continue
    _r = APIRouter(prefix=f"/{_m.module.replace('_', '-')}", tags=[_m.title.lower()])

    def _make(m: ModuleStatus):
        async def status() -> ModuleStatus:
            return m
        return status

    _r.add_api_route("/status", _make(_m), methods=["GET"], response_model=ModuleStatus, summary=f"{_m.title} status (Phase {_m.phase})")
    PLANNED_ROUTERS.append(_r)
