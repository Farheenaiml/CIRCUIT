# CIRCUIT Emergent Phase 2 Feature Audit

**Audit date:** 2026-12-06
**Scope:** Repository under `/app`, current SQLite demo runtime, existing API/UI contracts and tests. The audit did not contact MongoDB or use any paid model API. Existing preview records were inspected read-only.

## Executive assessment

The workspace has a substantive CIRCUIT Phase 1–5 foundation already. CSV upload/versioning, preprocessing, two numerical detectors, deterministic RCA, investigator/skeptic review, counterfactuals, ledger, replay and rank-stability code exist. Several advertised workflows are partial, however: maintenance/inspection ingestion endpoints do not exist; Hybrid RAG and local embeddings are absent; retrieval currently assembles asset/case records without hard dataset-version and historical cutoff filtering; and there is no machine-trip-indicator ingestion contract. Reporting lists existing reports but does not generate/export them. Fault Injection Lab is a planned status endpoint only.

The live SQLite preview has eight datasets at audit time, including the user-uploaded `DS-6B8D711A` and `DS-FBCDF346`. These were preserved. `sentence_transformers` and `torch` are not installed; `scikit-learn`, NumPy and TF-IDF are present.

Priority for implementation is the evidence-grounded synthetic workflow and retrieval scoping, before any optional Phase 8 feature work. This document records the pre-implementation state; Phase 2 changes and measured verification belong in `CIRCUIT_EMERGENT_PHASE2_REPORT.md`.

## Feature matrix

| # | Feature | Status | Implementation / endpoint evidence | Dependencies and test coverage |
|---|---|---|---|---|
| 1 | CSV ingestion and validation | **IMPLEMENTED** | `backend/app/services/ingestion.py`: `POST /api/ingestion/datasets`, `GET /api/ingestion/datasets`, dataset detail and series routes. Requires timestamp plus numeric sensor column, profiles quality, hashes/stores raw CSV. | pandas, FastAPI multipart. `test_csv_profile.py`; preview upload exercised previously. |
| 2 | Dataset versioning | **IMPLEMENTED** | `register_dataset` creates `DatasetVersion`, retains old versions and selects a requested/current version. | `test_sqlite_persistence.py`; preview v1/v2 verified. |
| 3 | Sensor preprocessing | **IMPLEMENTED** | `backend/app/analytics/preprocessing.py`: UTC/epoch parsing, numeric coercion, sorting, duplicate averaging, bounded interpolation, optional trailing median; lineage persisted/returned. | pandas/NumPy. `test_csv_profile.py`. |
| 4 | Robust Z-score | **IMPLEMENTED** | `backend/app/analytics/detectors.py`; `POST /api/anomaly/runs` detector `robust_z`. | NumPy/pandas; `test_detection_engine.py`; preview detector run verified. |
| 5 | Isolation Forest | **IMPLEMENTED** | Same detector module and endpoint, seeded `random_state=42`, chronological baseline. | scikit-learn; `test_detection_engine.py`. |
| 6 | Machine-trip and shutdown detection | **PARTIAL** | `anomaly._resolve_trip` accepts explicit `trip_at` or linked case downtime; detector separately infers multi-sensor shutdown and labels intervals. No CSV operating-state/trip column contract: preprocessing discards nonnumeric columns and no alarm/trip-log upload endpoint exists. | pandas/NumPy. Shutdown separation tests exist; exact trip-indicator ingestion is not tested. |
| 7 | Maintenance-record ingestion | **PARTIAL** | `MaintenanceEvent` contract, asset maintenance GET, deterministic seed records and SQLite persistence exist. No API endpoint for ingesting maintenance records. | Pydantic/SQLite adapter. No dedicated record-ingestion test. |
| 8 | Inspection-record ingestion | **PARTIAL** | Inspection findings can be represented as seeded `EvidenceItem` or a maintenance event with `event_type=inspection`; evidence GET exists. No inspection ingestion endpoint or distinct inspection persistence model. | Existing evidence/maintenance contracts. No dedicated ingestion test. |
| 9 | TF-IDF retrieval | **IMPLEMENTED** | `backend/app/analytics/rca.py`: sklearn word/bi-gram TF-IDF; `GET /api/rca/retrieve`; deterministic RCA invokes TF-IDF over its `Doc` set. | scikit-learn. Pure RCA tests cover deterministic behavior and contradictions, but no retrieval benchmark. |
| 10 | Semantic embedding retrieval | **MISSING** | No Sentence Transformer implementation or semantic endpoint was found. | `sentence-transformers/all-MiniLM-L6-v2` unavailable in environment; neither `sentence_transformers` nor `torch` is installed. No embedding tests. |
| 11 | Hybrid RAG | **MISSING** | No RRF or hybrid retrieval module. Current retrieval method metadata explicitly says TF-IDF. | No model/cache/fusion dependencies or tests. |
| 12 | Deterministic RCA | **IMPLEMENTED** | `backend/app/analytics/rca.py` and `backend/app/services/rca.py`: fixed documented formula, sensor/temporal/rule checks, contradiction penalty; `POST /api/rca/analyses`. | pandas, NumPy, sklearn. `test_rca_phase3.py`; prior live preview RCA verified. |
| 13 | Evidence citations | **PARTIAL** | Cited records are stored in RCA analysis; `/api/rca/records/{ref_id}` resolves evidence, maintenance, anomaly, run and version. Seeded citations are hash-backed. Retrieved maintenance records use a calculated `record_hash`, but are not stored as evidence items, and retrieval scoping gaps can make citations historically inappropriate. | Pydantic, SHA-256. RCA tests cover source-only citations; no full citation integration suite. |
| 14 | Investigator and Skeptic agents | **IMPLEMENTED** | `backend/app/services/agents.py`: `/api/agents/reviews` and listing/detail; validates citations, has deterministic fallback, does not alter scores. Default request mode is `llm`; deterministic mode is available. | `emergentintegrations`; no paid call made for this audit. No unit test identified for deterministic agent routes. |
| 15 | Counterfactual Lab | **IMPLEMENTED** | `backend/app/services/counterfactual.py`: recomputes real ranking with excluded evidence/weights; save/list/load/archive APIs. | Reuses RCA. Existing API-check script exists; no isolated unit suite found for recomputation. |
| 16 | Evidence Ledger | **IMPLEMENTED** | `backend/app/services/ledger.py`: SHA-256 append chain and verification endpoints. SQLite startup seeds chain; SQLite GET/verify does not append. **Mongo GET/verify calls `_seal()` and can append**, so read-only property is true for configured preview SQLite, not all backends. | hashlib/SQLite transactions. `test_phase5_ledger_replay_stability.py` directly connects to Mongo and was not run. |
| 17 | Incident Replay | **PARTIAL** | `backend/app/services/replay.py`: bundle and playhead endpoints; evidence has `available_at`, snapshots hide later-available evidence. Replay bundles still include future events/intervals marked by timing; consumers must honor availability. | pandas. Existing phase-5 API check/test file; no separate unit tests identified here. |
| 18 | Rank Stability | **IMPLEMENTED** | `backend/app/services/stability.py`: seeded deterministic perturbations through actual RCA; output disclaims correctness probabilities. | Python `random`, RCA. Test module exists (`test_phase5_ledger_replay_stability.py`) but is Mongo-coupled. |
| 19 | Investigation export | **MISSING** | `GET /api/reports` only lists `InvestigationReport` records. No export generation/download route found. | Report schema exists; no export implementation/tests. |
| 20 | Fault Injection Lab | **MISSING** | `backend/app/services/planned.py` registers a phase-8 `/api/benchmark/status` module-status endpoint only. No fault injection workflow. | Benchmark contract only; no tests. |
| 21 | Reports | **PARTIAL** | `/api/reports` lists stored report metadata; route summary explicitly says generation arrives in Phase 8. | Pydantic report contract; no generation tests. |
| 22 | SQLite persistence | **IMPLEMENTED** | `backend/app/core/sqlite.py` collection-compatible adapter; selected explicitly by `DATABASE_BACKEND=sqlite`; WAL, schema/version checks, transactions, JSON payload records and relationship enforcement. | sqlite3. `test_sqlite_persistence.py`; active preview reports SQLite and health `ok`. |
| 23 | Emergent preview integration | **IMPLEMENTED** | Supervisor serves Vite on port 3000 and FastAPI on 8001; `/api` proxy works. `frontend/src/lib/api.ts` forces same-origin `/api` on Emergent preview hostnames. | Browser smoke tests from preceding preview task; hosted-volume durability remains unverified. |

## Retrieval scoping defect found

`backend/app/services/rca.py::_docs` gathers all evidence associated with a case and all maintenance records for its asset. For sensor evidence it looks up the latest version for the source dataset rather than constraining the current investigation's selected dataset version. Maintenance/evidence are later given temporal weights during scoring, but `GET /api/rca/retrieve` constructs its document list first and ranks it without a hard pre-ranking historical cutoff. Therefore time weighting is not an adequate substitute for required hard asset/version/history filtering. This is a verified defect to address before asserting historical Hybrid RAG safety.

## Synthetic-case assessment

`backend/app/seed/compressor_case.py` already produces reproducible synthetic C-201 sensor data, multiple asset histories, maintenance entries, seeded evidence, case timeline and seeded hypotheses. `TRIP_H=60` and fixed seed `42` exist. It is not a suitable independent retrieval benchmark as-is:

- The known answer and hypothesis IDs are embedded in the same seed module as the evidence/RCA seed links.
- There is no separate testing-only ground-truth manifest.
- Existing seeded evidence uses hand-assigned hypothesis links/contributions, so it cannot prove that a new retrieval pipeline inferred relevance.
- Seeded records include an after-trip inspection and records belonging to other assets; they are useful for exclusion checks, but no automated assertions currently cover leakage.
- The live preview already holds user-uploaded datasets; the new Phase 2 demonstration must use a separate explicitly synthetic dataset and must not overwrite those records.

## Advanced feature and safety findings

- UI/API contracts are defined in `frontend/src/lib/api.ts`, `frontend/src/lib/types.ts` and `backend/app/contracts/`; no frontend redesign is needed for backend verification.
- Investigator/Skeptic requests default to LLM mode. For no-paid-API verification use `mode: "deterministic"`; no LLM should be called.
- `reporting.py` is list-only; `planned.py` exposes only status for planned modules.
- SQLite persistence is explicitly active in this workspace's `.env`, but persistence across hosted teardown/redeploy remains unverified.
- Do not run `test_phase5_ledger_replay_stability.py` or `phase5_api_check.py` without isolating their direct Mongo writes; they are not safe against a production Mongo database.
- Do not run seed reload in the user's live preview while creating a demonstration: it can replace synthetic records. Use a uniquely named dataset/case, scoped SQLite fixture, or temporary database for tests.

## Next implementation priorities

1. Make a separate reproducible synthetic compressor dataset and ground-truth manifest for tests only.
2. Provide validated persistence of associated synthetic maintenance/inspection evidence without cross-asset/version contamination.
3. Implement hard scoping for asset, selected dataset version, and investigation cutoff before lexical or semantic ranking.
4. Add Hybrid RAG only if a local model can be installed/loaded safely; otherwise explicitly label TF-IDF fallback and do not claim semantic/hybrid execution.
5. Test retrieval metrics, contradictory evidence, future/other-asset/version exclusions, and citation resolution on stored isolated records.
6. Exercise existing agent deterministic fallback, counterfactual, ledger, replay and rank stability against the isolated case; document genuine Phase 8 gaps instead of building placeholder features.

## Post-implementation status

The Phase 2 scope above has now been implemented and verified as recorded in `CIRCUIT_EMERGENT_PHASE2_REPORT.md`.

| Area | Updated status |
|---|---|
| Reproducible C-201 dataset and test-only ground truth | **PASS** — deterministic 433-row fixture; truth file is not passed into detectors, retrieval, or RCA. |
| Maintenance and inspection ingestion | **PASS** — validated API routes, timezone-aware timestamps, asset/case/version checks, and SQLite relationship enforcement. |
| Dataset/version/time retrieval isolation | **PASS** — candidates are filtered before ranking; missing timestamps and future records are excluded when a historical cutoff is supplied. |
| Semantic and hybrid retrieval | **PASS** — local CPU Sentence Transformer tested on paraphrased maintenance evidence; TF-IDF-only callers remain available. |
| Cold model startup | **PASS** — requests return TF-IDF fallback immediately with an explicit warning while the local model warms asynchronously; hybrid is used once ready. |
| RCA and citations | **PASS** — deterministic formula is unchanged; semantic matches add related citations, while only existing rules determine support/contradiction. |
| SQLite end-to-end | **PASS** — isolated HTTP workflow covers upload, v2 creation, maintenance/inspection, detector, RCA, retrieval, citations, invalid CSV, and reopen persistence. |
| Emergent preview | **PASS** — the browser exercised the actual upload, detector, navigation, and rendered RCA flows; live SQLite API and persistence were verified. |
| Investigation export / Fault Injection Lab | **MISSING** — Phase 8 generation/export and lab execution remain outside Phase 2; no success is simulated. |

No MongoDB connection or write was used for this implementation or verification.
