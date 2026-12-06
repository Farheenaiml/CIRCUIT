# CIRCUIT

### Explainable anomaly detection and root-cause analysis for industrial assets

> Other tools give you an answer. CIRCUIT gives you an argument you can audit.

CIRCUIT is a research and demonstration application for exploring industrial
anomaly detection and evidence-based root-cause analysis. It pairs a React and
TypeScript interface with a FastAPI service, supports a local SQLite demo and
MongoDB deployments, and keeps evidence provenance visible throughout an
investigation.

**Status:** Research/demo software. CIRCUIT has not been validated for
production, industrial operations, or safety-critical decisions. It has no
application authentication or authorization.

## What it does

- Ingests sensor CSV files, associates them with assets, versions datasets, and
  reports data-quality and timestamp-normalization results.
- Runs Robust Z-score and Isolation Forest anomaly detectors against an
  operating baseline, with trip-aware scoring.
- Retrieves evidence using TF-IDF, local semantic embeddings, or hybrid
  retrieval when the embedding model is available.
- Produces deterministic, evidence-linked root-cause rankings with supporting
  and contradicting records, scoped by asset, dataset version, and time.
- Supports Investigator and Skeptic reviews, counterfactual rescoring, an
  append-only hash-linked evidence ledger, incident replay, and rank-stability
  analysis.
- Generates JSON and PDF reports and includes an in-memory synthetic fault
  evaluation lab.

All bundled seed data and test fixtures are synthetic. Rankings describe
evidence fit; they are not probabilities, causal proof, or engineering
recommendations. The hybrid retrieval benchmark is a small synthetic
demonstration, not evidence of industrial accuracy.

## Architecture

```text
frontend/                     React 19, TypeScript, Vite
  src/pages/                  Application workflows
  src/components/             Shared UI and domain components
  src/lib/                    API client, types, and query hooks

backend/                      FastAPI application
  main.py                     Application entrypoint
  app/contracts/              Pydantic API contracts
  app/core/                   Configuration, database adapters, errors
  app/analytics/              Preprocessing, detection, retrieval, RCA
  app/seed/                   Deterministic synthetic demo data
  app/services/               API workflows and business logic
  tests/                      Isolated tests and synthetic fixtures
```

The browser calls the API under `/api`. The backend selects either MongoDB or
SQLite explicitly; SQLite is not a silent fallback when MongoDB is unavailable.
Uploaded files and generated report artifacts are stored in the configured
filesystem directory, separately from database records.

## Requirements

- Python 3.11 or newer
- Node.js 18 or newer
- Yarn 1.22.22 (the version declared by `frontend/package.json`)

## Run locally

The example configuration uses SQLite for a self-contained demo. It creates
local database and upload files under `backend/storage/`; those files are
ignored by Git.

### 1. Start the backend

```bash
cd backend
cp .env.example .env
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

On Windows PowerShell, activate the environment with
`.venv\Scripts\Activate.ps1`.

The bundled seed is synthetic and is loaded automatically. The local SQLite
database is persistent between restarts; remove it only when you intend to reset
your local demo. The API health check and interactive API documentation are
available at:

- `http://127.0.0.1:8000/api/health`
- `http://127.0.0.1:8000/api/docs`

### 2. Start the frontend

In another terminal:

```bash
cd frontend
cp .env.example .env
yarn install --frozen-lockfile
yarn dev --host 127.0.0.1
```

Open the Vite URL printed in the terminal (by default,
`http://localhost:5173`). The example backend CORS configuration allows both
`localhost:5173` and `127.0.0.1:5173`.

## Configuration

Copy the relevant `.env.example` to `.env` for local development. Never commit
`.env` files or put credentials in frontend variables; frontend environment
values are exposed to browser code.

### Backend

| Variable | Purpose |
| --- | --- |
| `DATABASE_BACKEND` | `sqlite` or `mongodb`. The application default is `mongodb`; the checked-in local example explicitly selects `sqlite`. |
| `SQLITE_DATABASE_PATH` | SQLite database path. Relative paths resolve from `backend/`. |
| `STORAGE_DIR` | Required directory for uploaded CSVs and generated report files. Relative paths resolve from `backend/`. |
| `MONGO_URL` | MongoDB connection string, required only when `DATABASE_BACKEND=mongodb`. Keep credentials private. |
| `DB_NAME` | MongoDB database name, required only in MongoDB mode. |
| `CORS_ORIGINS` | Comma-separated browser origins allowed by the backend. Use explicit local origins; do not use `*` for a public deployment. |
| `MAX_UPLOAD_MB` | Maximum upload size in megabytes; defaults to `50`. |
| `APP_ENV` | Environment label; defaults to `development`. |

The optional LLM review adapter used in the original hosted environment is not
included in the public dependency set. Deterministic Investigator and Skeptic
reviews work without it. Requests for LLM reviews use the application's
deterministic fallback when the optional adapter is unavailable.

### Frontend

| Variable | Purpose |
| --- | --- |
| `REACT_APP_BACKEND_URL` | Backend base URL without `/api`; use `http://127.0.0.1:8000` for the local demo. On supported hosted preview origins, the client uses same-origin `/api` requests. |

## Tests and builds

Backend tests are configured to use temporary SQLite storage and prevent
network access; do not override these safeguards to point tests at a hosted
database.

```bash
cd backend
python -m pytest -q

cd ../frontend
yarn typecheck
yarn build
```

To reproduce the isolated hybrid retrieval benchmark from `backend/` when its
embedding model is already cached locally:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
  python -m app.analytics.retrieval_evaluation
```

The benchmark uses a small synthetic corpus. Its scores and single-run latency
measurements should not be interpreted as production performance or
generalization results.

## API overview

All endpoints are mounted under `/api`. Structured errors follow the
`{"error":{"code","message","details","request_id"}}` shape.

| Area | Representative endpoints |
| --- | --- |
| Health and dashboard | `GET /health`, `/system/config`, `/system/modules`, `/dashboard/summary` |
| Assets and data | `/assets`, `/assets/{id}`, `/assets/{id}/series`, `/ingestion/datasets`, `/ingestion/datasets/{id}` |
| Detection | `/anomaly/runs`, `/anomaly/runs/{id}`, `/anomaly/intervals` |
| RCA and evidence | `/rca/analyses`, `/rca/retrieve`, `/rca/records/{ref_id}`, `/rca/method` |
| Reviews and counterfactuals | `/agents/reviews`, `/counterfactual/evaluate`, `/counterfactual/scenarios` |
| Ledger and replay | `/ledger/{case_id}`, `/ledger/{case_id}/verify`, `/ledger/{case_id}/seal`, `/replay/{case_id}` |
| Stability and reports | `/stability/evaluate`, `/reports`, `/reports/{id}/download` |
| Synthetic fault evaluation | `/benchmark/status`, `/benchmark/evaluate` |

For complete request and response schemas, run the backend and open `/api/docs`.

## Data, safety, and deployment boundaries

- The bundled asset, incident, and maintenance records are synthetic.
- Detector flags and sensor contributions indicate statistical association,
  not causation. RCA scores rank evidence fit and are not probabilities.
- Replay is retrospective; stability results describe tested perturbations,
  not confidence or likelihood.
- SQLite is intended for local demos and tests, not high-volume or
  high-concurrency production use.
- CIRCUIT has no authentication or authorization layer and has not undergone a
  formal security, privacy, or production-readiness review.
- Do not expose this application publicly as-is, connect it to machine-control
  systems, or use its output for safety-critical decisions.

## Project documentation

- [Architecture](./ARCHITECTURE.md)
- [Local demo and deployment boundaries](./DEPLOYMENT_GUIDE.md)
- [Feature verification](./FEATURE_VERIFICATION.md)
- [Known limitations](./KNOWN_LIMITATIONS.md)
- [Hybrid retrieval benchmark](./CIRCUIT_HYBRID_RAG_BENCHMARK.md)
- [Demo script](./CIRCUIT_DEMO_SCRIPT.md) and [checklist](./CIRCUIT_DEMO_CHECKLIST.md)
- [Publication checklist](./CIRCUIT_PUBLICATION_CHECKLIST.md)
