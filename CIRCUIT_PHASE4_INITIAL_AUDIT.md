# CIRCUIT Phase 4 Initial Audit

**Scope:** Workspace source, prior phase reports, available backend tests, and a read-only check of the SQLite preview. The feature matrix records the initial implementation baseline; the continuation addendum below records verified follow-up work. This is not a production-readiness claim. No preview writes were made. No MongoDB inspection was performed.

## Executive summary

CIRCUIT has substantial functioning pieces: CSV ingestion and versioning, two anomaly detectors, deterministic evidence-based RCA, hybrid retrieval with a transparent fallback, counterfactual analysis, a hash-linked ledger, retrospective replay, rank stability, and JSON reporting. Phase 3 isolated tests and the prior browser interactions are useful evidence, but do not constitute a full Phase 4 release verification.

Important gaps remain: the Fault Injection Lab is a status-only placeholder; PDF export is absent; the retrieval evaluation has only three synthetic queries; full browser navigation has not been verified; the public deployment story is incomplete; and API version metadata still says `2.0.0-phase1`. The deployment is a research/demo prototype, not an industrial safety or control system.

## Feature audit

| # | Feature | Status | Source/API evidence | Test/browser evidence and limitations |
|---:|---|---|---|---|
| 1 | Dashboard | WORKING | `frontend/src/pages/Dashboard.tsx`; `GET /api/dashboard/summary` | Prior Phase 2 browser report records populated dashboard data. Not rechecked in this audit. |
| 2 | Assets | WORKING | `frontend/src/pages/Assets.tsx`, `AssetDetail.tsx`; `/api/assets` and asset detail/series APIs | Prior Phase 2 browser report records Assets navigation. Asset-detail page not separately verified in the latest browser pass. |
| 3 | Ingestion | WORKING | `frontend/src/pages/Upload.tsx`; `POST /api/ingestion/datasets` | Prior Phase 2 browser upload and isolated API workflow passed. No new upload was made in this audit. |
| 4 | Dataset versioning | WORKING | ingestion service and `DatasetVersion`; dataset detail version selector | Prior Phase 2 isolated and preview API checks verified versions. |
| 5 | Sensor profiling | WORKING | ingestion/preprocessing and quality report UI | Prior CSV-profile and isolated API tests cover quality checks; browser rendering was exercised in the Phase 2 workflow. |
| 6 | Robust Z-score | WORKING | `backend/app/analytics/detectors.py`; `POST /api/anomaly/runs` | Isolated detector tests and prior synthetic workflow passed. |
| 7 | Isolation Forest | WORKING | same detector service, configured detector selection | Isolated detector tests and prior synthetic workflow passed. |
| 8 | Anomaly visualization | PARTIAL | Dataset detail and investigation views overlay intervals on sensor charts | Component paths and previous preview use exist; no Phase 4 all-page browser sweep or independent visualization assertion. |
| 9 | Trip/shutdown detection | PARTIAL | Detector accepts a supplied trip time/case downtime and separates inferred shutdown intervals | Synthetic tests cover separation. A general alarm/trip-log CSV ingestion contract is not established by the audit. |
| 10 | Maintenance ingestion | WORKING | `POST /api/assets/{asset_id}/maintenance` | Phase 2 isolated workflow and synthetic preview ingestion were recorded as passing. |
| 11 | Inspection ingestion | WORKING | `POST /api/assets/{asset_id}/inspections` | Phase 2 isolated workflow and synthetic preview ingestion were recorded as passing. |
| 12 | TF-IDF retrieval | WORKING | `backend/app/analytics/hybrid_rag.py`; `/api/rca/retrieve` | Isolated retrieval tests and Phase 3 synthetic evaluation executed. |
| 13 | Semantic retrieval | PARTIAL | local Sentence Transformer path in `hybrid_rag.py` | Prior local model evaluation executed, but only on a very small synthetic set; cold-start/model-unavailable behavior requires continued verification. |
| 14 | Hybrid RAG | PARTIAL | RCA invokes retrieval with hybrid mode; retrieval response records the mode actually used | Hybrid/semantic execution has only a three-query synthetic benchmark. The Phase 4 benchmark expansion and end-to-end mode verification remain open. |
| 15 | Deterministic RCA | WORKING | `backend/app/analytics/rca.py`, `backend/app/services/rca.py`; `POST /api/rca/analyses` | Existing isolated tests and seeded workflow passed; scores remain evidence-fit, not proof of cause. |
| 16 | Evidence citations/provenance | WORKING | RCA citation contracts and `/api/rca/records/{ref_id}` | Isolated tests and prior workflow checked source resolution/hashes. Phase 4 must test every citation in the full flow. |
| 17 | Investigator | PARTIAL | `backend/app/services/agents.py`; `POST /api/agents/reviews`, deterministic fallback | Deterministic mode exists and review citations are validated. LLM mode is separate and can use a paid/provider integration; it was not invoked here. |
| 18 | Skeptic | PARTIAL | Same review service with skeptic-specific deterministic fallback | Rule-based contradiction/alternative/missing-information output is available; complete browser and adversarial coverage remains unverified. |
| 19 | Counterfactual Lab | WORKING | `backend/app/services/counterfactual.py`; `POST /api/counterfactual/evaluate` | Isolated Phase 3 test covers real rescoring and rejection. UI controls are present; complete Phase 4 browser workflow remains unverified. |
| 20 | Evidence Ledger | WORKING | `backend/app/services/ledger.py`; GET/verify plus explicit `POST /api/ledger/{case_id}/seal` | Isolated integrity tests passed. No live sealing or tampering was performed in this audit. |
| 21 | Incident Replay | WORKING | `backend/app/services/replay.py`; bundle, snapshot, and retrospective RCA endpoints | Prior browser click recomputed four hypotheses at the playhead. It is explicitly retrospective and not persisted. |
| 22 | Rank Stability | PARTIAL | `backend/app/services/stability.py`; `POST /api/stability/evaluate` | Existing deterministic tests cover current weight/evidence perturbations. Broader Phase 4 perturbation and full UI verification remain open; frequencies are not probabilities. |
| 23 | Reports page | PARTIAL | `frontend/src/pages/Reports.tsx`; reports listing and generation controls | Page and controls were previously rendered. Browser-driven generation/download was deliberately not run against persistent preview storage. |
| 24 | JSON export | WORKING | `backend/app/services/reporting.py`; `POST /api/reports` and download route | Creation, verification, and download passed isolated API tests. No preview report was created. |
| 25 | PDF export | MISSING | No PDF route, generator, or PDF dependency was found in the audited implementation | Not implemented or tested. |
| 26 | Fault Injection Lab | MISSING | `frontend/src/pages/Benchmark.tsx` displays a phase placeholder; `backend/app/services/planned.py` exposes only planned status | No injection workflow exists. No benchmark was claimed or run. |
| 27 | SQLite persistence | WORKING | `backend/app/core/sqlite.py`, configured database abstraction | Isolated persistence/reopen tests passed. Hosted-volume persistence across container replacement remains unverified. |
| 28 | Error handling | PARTIAL | FastAPI structured error handlers; frontend `ApiError`, loading/error states | Focused invalid-input tests exist; complete page/API failure-path verification is pending. |
| 29 | API documentation | WORKING | FastAPI docs at `/api/docs`, OpenAPI at `/api/openapi.json` | Routes are registered by `backend/main.py`; complete public API contract review remains open. |
| 30 | Public deployment configuration | PARTIAL | `README.md`, `backend/.env.example`, backend startup entrypoint | No deployment guide or release workflow was found. Example defaults to MongoDB, CORS defaults to `*`, authentication is absent, and the API version remains `2.0.0-phase1`. Not suitable for unrestricted public deployment. |

## Page-by-page browser evidence

The following is evidence from prior reports, not a new complete navigation sweep.

| Page/route | Status | Evidence |
|---|---|---|
| Landing `/` | NOT VERIFIED | Source inspected; no browser test recorded. |
| Dashboard `/dashboard` | PASS (prior) | Phase 2 report records populated dashboard rendering. |
| Assets `/assets` | PASS (prior) | Phase 2 report records navigation and seeded assets. |
| Asset detail `/assets/:id` | NOT VERIFIED | Source inspected; no separately recorded browser interaction. |
| Ingestion `/upload` | PASS (prior) | Synthetic browser upload and dataset profile were recorded in Phase 2. |
| Dataset detail `/datasets/:id` | PARTIAL | API/version workflow passed; full Phase 4 browser coverage is not recorded. |
| Investigations `/investigations` | PASS (prior) | Phase 2 report records list rendering. |
| Investigation workspace `/investigations/:id` | PARTIAL | Prior workflows/API evidence exist; no current all-tabs sweep. |
| Counterfactual route | PARTIAL | Isolated behavior tested; full browser controls not verified. |
| Replay route | PASS (prior) | Recompute control executed and rendered four temporary hypotheses. |
| Ledger route | PARTIAL | Isolated verification tested; browser controls not fully exercised. |
| Benchmark `/benchmark` | MISSING | Page is a placeholder for the unimplemented lab. |
| Reports `/reports` | PARTIAL | Page/control rendering recorded; browser export not attempted. |
| Settings `/settings` | NOT VERIFIED | Source includes preferences and a seed-reload action; no browser interaction recorded. |
| Not found | NOT VERIFIED | Source contains a fallback route; not tested in browser. |

The prior browser console included a Vite HMR WebSocket-closed error. The tested pages still rendered, but the development diagnostic has not been independently resolved.

## Stage 2: preview data-safety investigation

### Legacy test and script

- `backend/tests/test_phase5_ledger_replay_stability.py` loads `frontend/.env` and `backend/.env`, creates a `requests.Session` pointed at `REACT_APP_BACKEND_URL`, and directly opens an `AsyncIOMotorClient` using `MONGO_URL`.
- The module mutates evidence `EV-0142-001`, inserts a temporary `EV-0142-TEST`, calls preview GET endpoints, and posts deterministic reviews. Its test fixture has `finally` cleanup for the evidence mutation and temporary row, but no pre-test database snapshot is available to independently confirm the final Mongo state.
- `backend/tests/phase5_api_check.py` is also unsafe: it accepts an arbitrary API URL, directly mutates Mongo evidence, and on an exception may call `/system/seed/reload`.
- `backend/tests/phase4_api_check.py` accepts an arbitrary API URL and creates scenarios, reviews, and RCA analyses without automatically deleting them; it requests LLM mode for some reviews.
- `backend/tests/rca_api_check.py` accepts an arbitrary API URL and uploads a dataset, then creates detector and RCA records; it only prints identifiers and does not clean them up.
- No legacy live-service test was run as part of this audit.

### Read-only preview review inventory

The preview `/api/system/config` response reported SQLite (`circuit_demo.sqlite3`), development environment, and API version `2.0.0-phase1`. A read-only GET of `/api/agents/reviews?case_id=INV-2026-0142` returned two investigator records associated with `RCA-B0D540AE`:

| Review ID | Created at (UTC) | Role | Generator |
|---|---|---|---|
| `REV-ECE213B9` | `2026-12-06T20:23:54.347187Z` | investigator | deterministic_fallback |
| `REV-4B7B8C64` | `2026-12-06T20:23:54.460188Z` | investigator | deterministic_fallback |

The legacy test source contains two deterministic review POSTs, and the current endpoint persists reviews. These two records coincide with the reported test window and are possible test artifacts. There is no before-test snapshot or captured response ID proving attribution; **neither record is classified as test-created**. No preview record was deleted or altered, and review text was not read.

### Test-isolation remediation

The following guards are now present in source:

- `backend/tests/conftest.py` refuses explicit MongoDB mode, `MONGO_URL`, and `REACT_APP_BACKEND_URL`; selects SQLite and a process-temporary database/storage directory; and blocks socket/DNS access for the pytest session.
- `backend/tests/test_phase5_ledger_replay_stability.py` skips at module import before loading `.env` or constructing clients.
- `backend/tests/phase4_api_check.py`, `phase5_api_check.py`, and `rca_api_check.py` exit immediately with refusal messages before importing or calling network/database clients.
- `backend/tests/test_test_safety.py` asserts the SQLite/temp configuration and checks the network guard.

**PASS** — `tests/test_test_safety.py`: 2 passed. **PASS** — latest full safe backend suite: 48 passed, 1 legacy module skipped, 2 deprecation warnings. Test execution used temporary SQLite and the session-wide network guard. The earlier Mongo fixture's external service isolation remains unknown; the configured host string `localhost` alone does not establish that.

## Initial disposition

- **Proceed safely:** isolated detector, retrieval, RCA, ledger, replay, counterfactual, report and frontend checks.
- **Do not proceed without more work:** PDF export, Fault Injection Lab, enlarged retrieval benchmark, full browser sweep, release/deployment documentation.
- **Do not do:** rerun the legacy live-service tests, inspect Mongo, delete the two possible review artifacts, reload seed, create a preview report, deploy, publish, or change permissions without explicit authorization.

## Continuation addendum

The following changes were implemented and verified after the initial feature audit:

- The RCA API now exposes exact retrieval modes (`tfidf`, `semantic`, `hybrid`, `tfidf_fallback`, `mixed`, or `none`) while retaining the existing descriptive `retrieval_method`.
- The synthetic retrieval challenge set expanded from 3 to 12 manually reviewed queries. TF-IDF scored Recall@3 0.9167, Recall@5 0.9167, MRR 0.8750, with 0 excluded-record leakage. Semantic/hybrid metric collection was not run because no local model was available; network is blocked in isolated tests.
- An Isolation Forest test exposed inferred-trip recovery rows being scored as faults. The detector now applies the inferred trip cutoff before constructing fault intervals; both detectors pass the shutdown/recovery tests.
- PDF rendering was added for stored JSON report snapshots, and the Reports page exposes JSON/PDF downloads. The synthetic Fault Injection Lab runs all four modeled fault types through both real detectors without writing to stored datasets.
- An isolated SQLite HTTP workflow now covers CSV upload/versioning, asset linking, detector run, RCA and citations, deterministic Investigator/Skeptic reviews, counterfactual evaluation/save, ledger seal/verify, replay, rank stability, JSON/PDF export, invalid CSV rejection, and persistence after database reopen. Full suite: 48 passed, 1 legacy module skipped.
- Frontend TypeScript check and production build both pass.
- Read-only preview navigation confirmed the updated Fault Injection Lab and Reports UI are visible. Dashboard/API data remained unavailable: same-origin `/api/health` timed out, pages showed API offline/loading states, and no browser runtime exception was recorded. No application write was made; the active preview database/backend mode could not be confirmed.
- The official NASA C-MAPSS catalog currently reports no downloadable data and non-public status. No real dataset was downloaded; real-data evaluation remains blocked.

These results update the baseline matrix but do not change the restrictions in the initial disposition: no MongoDB access, preview writes, public deployment, or publication was performed.
