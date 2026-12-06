# CIRCUIT v2.0 — The Flight Recorder for Machine Downtime

> Other tools give you an answer. CIRCUIT gives you an argument you can audit.

**Phase 1 of 8 — Foundation.** React + TypeScript (Vite) frontend, FastAPI backend, persistent MongoDB data model, design system and one reproducible SYNTHETIC compressor investigation. Phase 2–8 analytics (preprocessing, detection, retrieval, scoring, agents, counterfactuals, replay, ledger, benchmark, report generation) have contracts and routes but are **not implemented**, and the UI labels them "Coming in Phase X".

## Repository layout

```
backend/
  main.py                 FastAPI app (entrypoint: uvicorn main:app)
  server.py               Re-export of main.app (used by the hosted supervisor)
  requirements.txt  .env.example
  app/
    core/                 config (env), db (MongoDB/motor), errors (structured error envelope)
    contracts/            Pydantic v2 shared request/response contracts
      common.py           BaseDocument, Provenance, ErrorResponse, Page[T], ModuleStatus
      assets.py           Asset, SensorChannel, SensorSeries, MaintenanceEvent
      data.py             SensorDataset, DatasetVersion, DataQualityReport, TransformationLog
      evidence.py         EvidenceItem, SourceReference, AnomalyInterval
      investigation.py    InvestigationCase, Hypothesis, AgentReview, InvestigationReport, CaseDetail
      advanced.py         CounterfactualScenario, StabilityRun, LedgerRecord, BenchmarkRun
    seed/                 compressor_case.py (deterministic generator, seed 42), loader.py (idempotent)
    services/             one module per service boundary; planned.py = status-only Phase 2–8 routers
  storage/                local file storage (created at runtime, git-ignored)
frontend/
  index.html vite.config.ts tsconfig.json tailwind.config.js package.json .env.example
  public/images/          optimised local photography (Unsplash License)
  src/lib                 api.ts (typed client), types.ts (contract mirror), queries.ts (TanStack Query)
  src/store/ui.ts         Zustand UI state
  src/components/layout   AppShell, Sidebar, Topbar, CommandPalette
  src/components/common   MetricCard, AssetCard, SensorChart, EvidenceCard, HypothesisCard, InvestigationTimeline,
                          StatusBadge, OriginTag, EmptyState, LoadingSkeleton, ErrorState, EvidenceDrawer,
                          AnimatedTabs, EvidenceGraph, PhasePlaceholder, PageHeader, AnimatedNumber
  src/components/ui       shadcn-style primitives (Button, Switch)
  src/pages               one file per route
```

## Run locally

Prerequisites: Node.js 18+, Python 3.11+, MongoDB 6+ (local or remote URL).

### Backend

```bash
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # adjust MONGO_URL / DB_NAME
uvicorn main:app --reload                              # http://localhost:8000
```

The SYNTHETIC seed loads automatically on first start. API docs: http://localhost:8000/api/docs · OpenAPI: `/api/openapi.json`.

`requirements.txt` is a full environment freeze; the minimal set is `fastapi uvicorn motor pymongo pydantic python-dotenv python-multipart pandas`.

### Frontend

```bash
cd frontend
cp .env.example .env            # REACT_APP_BACKEND_URL=http://localhost:8000
npm install                     # or: yarn
npm run dev                     # http://localhost:5173
```

Other scripts: `npm run typecheck`, `npm run build` (output: `frontend/build`), `npm run preview`.
The backend `CORS_ORIGINS` must include the frontend origin (comma-separated, or `*`).

## Environment variables

| Variable | Where | Required | Purpose |
|---|---|---|---|
| `MONGO_URL` | backend | yes | MongoDB connection string |
| `DB_NAME` | backend | yes | Database name |
| `STORAGE_DIR` | backend | yes | File storage directory (relative paths resolve from `backend/`) |
| `CORS_ORIGINS` | backend | no (`*`) | Allowed origins |
| `APP_ENV` | backend | no | Environment label |
| `MAX_UPLOAD_MB` | backend | no (50) | Upload size limit |
| `REACT_APP_BACKEND_URL` | frontend | yes | Backend base URL (without `/api`) |

No credentials are hardcoded. Phase 1 has no authentication.

## API (all under `/api`)

Errors always return `{"error": {"code", "message", "details", "request_id"}}`.

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | service + DB ping |
| GET | `/system/config` | non-secret runtime config |
| GET | `/system/modules` | 16 service boundaries with phase + status |
| POST | `/system/seed/reload` | reload SYNTHETIC seed (seeded records only) |
| GET | `/dashboard/summary` | aggregates computed from stored records |
| GET | `/assets`, `/assets/{id}` | `?status=&q=` |
| GET | `/assets/{id}/series` | `?sensors=a,b&max_points=` |
| GET | `/assets/{id}/maintenance` | |
| POST | `/ingestion/datasets` | multipart `file` (.csv), `name`, optional `asset_id` |
| GET | `/ingestion/datasets`, `/ingestion/datasets/{id}` | versions, quality report, transformation log, preview |
| GET | `/investigations`, `/investigations/{id}`, `/investigations/{id}/hypotheses` | |
| GET | `/evidence`, `/evidence/{evidence_id}` | `?case_id=&hypothesis_id=&polarity=` |
| GET | `/anomaly/intervals` | seeded labels only |
| GET | `/reports` | listing only |
| GET | `/{preprocessing,log-extraction,retrieval,knowledge-graph,rca-scoring,agents,counterfactual,stability,replay,ledger,benchmark}/status` | planned modules |

## Phase 2 — anomaly detection

- `POST /api/anomaly/runs` `{dataset_id, version?, detector: "robust_z"|"isolation_forest", threshold?, baseline_fraction=0.4, smoothing_window=3, case_id?, trip_at?}` → run, intervals and score series. `GET /api/anomaly/runs?dataset_id=&case_id=`, `GET /api/anomaly/runs/{id}`.
- `GET /api/ingestion/datasets/{id}/series?version=` → preprocessed UTC series plus lineage. Upload with form field `dataset_id` to add a new version to an uploaded dataset.
- Preprocessing (`app/analytics/preprocessing.py`): Unix epoch (s/ms/µs/ns, inferred by magnitude) or ISO → UTC, numeric coercion, chronological sort, duplicate-timestamp averaging, time interpolation (max 3 gaps), optional trailing rolling median. Every step is recorded as lineage.
- Detectors (`app/analytics/detectors.py`): the baseline is the earliest `baseline_fraction` of operating rows before the trip, and all statistics are fitted only there. Robust Z = (x − median)/(1.4826·MAD), falling back to mean absolute deviation or std; constant channels are skipped with a reason. Isolation Forest (200 trees, `random_state=42`) is trained on baseline rows, and its threshold is a quantile of the baseline scores.
- Shutdown rows (≥50% of sensors below baseline at z < −6) and all rows after the trip are excluded from fault scoring. They are reported as `shutdown` intervals, never as faults. Fault intervals are labelled `pre_trip` / `post_trip`.
- Sensor contribution = each sensor's share of summed |robust z| inside flagged points. This is a statistic, not a causal attribution.


## Phase 3 — evidence-based RCA

- `POST /api/rca/analyses` `{case_id}` (latest detector run), `{case_id, use_seeded_labels:true}` or `{run_id}` (uploaded dataset → limited-confidence signature findings).
- `GET /api/rca/analyses`, `/api/rca/analyses/{id}`, `/api/rca/method` (weights, rules), `/api/rca/retrieve?case_id=&q=`, `/api/rca/records/{ref_id}`.
- Score: `final = (0.20·T + 0.30·S + 0.20·M + 0.30·R) × (1 − 0.6·C)`. Sensor flags are association, not causation.
- Tests: `cd backend && python -m pytest tests/test_rca_phase3.py -q`.

## Phase 4 — AI review & counterfactual lab

- `POST /api/agents/reviews` `{analysis_id, role: investigator|skeptic, mode: llm|deterministic}`; `GET /api/agents/reviews`.
- `POST /api/counterfactual/evaluate`, `/api/counterfactual/scenarios` (POST, GET, GET /{id}, DELETE = soft archive).
- LLM reviews never change RCA scores. Tests: `python backend/tests/phase4_api_check.py <BASE_URL>`.

## Data honesty

- Seeded records carry `synthetic: true` and `provenance` (`generator`, `seed: 42`).
- Hypothesis `prior_score` and evidence `contribution` are hand-set **seeded priors** (`*_basis = "seeded_prior"`), tagged `SEEDED PRIOR` in the UI.
- Anomaly intervals are seeded labels (`method = "seeded_label"`, `score = null`).
- Tagged `COMPUTED`: dataset quality checks, SHA-256 file fingerprints, evidence content hashes, dashboard counts.
- Nothing is randomised per request; the generator runs once with `random.Random(42)`.

## Design system

Tokens (`frontend/tailwind.config.js`): bg `#0B0B0C`, surface `#141416`, card `#1C1C1F`, elevated `#252528`, line `#303034`, fg `#F5F5F4`, fg2 `#A1A1AA`, muted `#71717A`, amber `#D4A24C`, crit `#C0504D`, ok `#6FA58A`. Type: Geist + JetBrains Mono. Motion honours `prefers-reduced-motion` and the in-app Settings override.

## Image credits

Photography from Unsplash (Unsplash License), stored locally in `frontend/public/images/` with a monochrome treatment.
