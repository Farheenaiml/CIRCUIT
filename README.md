# CIRCUIT

### Explainable anomaly detection and root-cause analysis for industrial assets

> Other tools give you an answer. CIRCUIT gives you an argument you can audit.

CIRCUIT is a research and demonstration application for exploring industrial
anomaly detection and evidence-based root-cause analysis. It pairs a React and
TypeScript interface with a FastAPI service, supports a local SQLite demo and
MongoDB deployments, and keeps evidence provenance visible throughout an
investigation.

**Status:** Research/demo software. CIRCUIT has not been validated for
production, industrial operations, or safety-critical decisions. Optional
email/password accounts isolate each account's workspace; the shared demo is
read-only.

Explanation Video Link : [https://drive.google.com/file/d/1qprqBWd6m0TBj9ztue1zVnu7bAWZ9pIR/view?usp=sharing](url)
AI Generated Video Link: [https://drive.google.com/file/d/1Nbvtoxq5hC_hfp-DlFoM1bTzsazIVNrt/view?usp=sharing](url)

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

For an uploaded-data investigation, upload a timestamped CSV in **Dataset
ingestion** and link it to an asset. In **Investigations**, choose **New
investigation**, select that uploaded dataset, enter one or more candidate
causes, and optionally enter the trip time. Run detection in the case's **Detection** tab, then
rank causes and generate Investigator/Skeptic reviews. Dataset-only root-cause
analysis is also available from the dataset's **Root-cause findings** tab.
Uploaded records and calculations are distinguished from synthetic seed data
in the interface.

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

Set `GROQ_API_KEY` in `backend/.env` to enable Groq-backed AI reviews and the
in-app assistant. The key stays on the backend; do not put it in frontend
configuration. The assistant sends the current route and visible page text to
the backend and Groq when a question is submitted. It does not capture images
or chart pixels. Without a key, AI reviews explicitly use the deterministic
fallback and assistant requests report that Groq is not configured.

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
| `AUTH_ENABLED` | Enables account sign-up/sign-in and the public read-only demo. Defaults to `false` in development and `true` when `APP_ENV=production`. |
| `AUTH_JWT_SECRET` | Random signing secret of at least 32 bytes. Required when authentication is enabled; keep it private. Tokens expire after 8 hours. |
| `GROQ_API_KEY` | Optional server-side key for Groq chat and AI reviews. Never expose it in frontend variables. |
| `GROQ_MODEL` | Optional Groq model name; defaults to `llama-3.3-70b-versatile`. |

When enabled, users can create an account with an email and a password of at
least 12 characters, then sign in again after signing out. Each account gets
its own database workspace and file-storage directory. **Continue with demo**
opens shared seeded data with read-only access. Account passwords are hashed;
the browser holds the bearer token in session storage, and signing out clears
it. Email verification and password recovery are not implemented, so configure
an email provider and those flows before using this as a public production
service. Public registration should also be protected with rate limiting.

`GET /api/health`, `GET /api/auth/status`, `POST /api/auth/login`,
`POST /api/auth/signup`, `POST /api/auth/demo`, and the API
documentation/schema routes remain public; application data requires a valid
bearer token. Demo tokens are restricted to read-only API requests.

## Deploy: Render backend + Vercel frontend

Deploy the backend first so you can set its URL in the Vercel build. The
repository includes a root-level `render.yaml` Blueprint configured for
Render's Free web service plan and SQLite. You do not need MongoDB or Atlas.

1. **Push `render.yaml` to GitHub.** Render can only read the Blueprint after
   the file is in the connected repository.
2. **Create the Render Blueprint.** In Render choose **New → Blueprint**
   (not **New → Web Service**), connect this repository and branch, then apply
   the Blueprint. It installs the lean `backend/requirements-render.txt` on
   Python 3.12 to avoid the Python 3.14 dependency conflict and unnecessary
   Torch/CUDA downloads. Semantic retrieval will use the app's TF-IDF fallback
   on this deployment. The Blueprint creates a Free Python web service with
   the backend root directory, install/start commands, health check, SQLite
   paths, authentication secret generation, and CORS for local development.
   Enter a newly rotated Groq key if Render prompts for `GROQ_API_KEY`; that
   key is optional.
3. **Wait for the Render deploy.** Copy the new service URL (for example,
   `https://circuit-backend.onrender.com`). The Blueprint uses `/tmp` for
   SQLite and uploads because the Free plan has no persistent disk.
4. **Create the Vercel frontend.** Import the same GitHub repository in Vercel
   and set **Root Directory** to `frontend`. Use the Vite preset, build command
   `yarn build`, and output directory `build`. Add this environment variable for
   Production (and Preview too, if you intend to use preview deployments):
   - `REACT_APP_BACKEND_URL=https://your-render-service.onrender.com`
     (backend base URL only; do not append `/api`).

   Deploy and copy the Vercel production domain.
5. **Lock CORS to the real frontend origin.** In Render, change
   `CORS_ORIGINS` to the exact Vercel origin, such as
   `https://your-project.vercel.app`—no path and no trailing slash. Include
   your custom domain as another comma-separated origin if you use one. Save
   the variable and let Render redeploy.
6. **Verify.** Open
   `https://your-render-service.onrender.com/api/health`, then open the Vercel
   site. Create an account and sign out/in again; also try **Continue with
   demo** and confirm the read-only demo loads. Uploads and report downloads
   may work on the Free instance, but saved files are temporary and can be lost.

The Free Render service sleeps when idle and uses an ephemeral filesystem.
Therefore **SQLite accounts, uploaded data, and reports are temporary** and
may be lost when Render restarts, redeploys, or replaces the instance. This is
for trying the app, not durable storage; durable SQLite needs a paid persistent
disk and one service instance. The frontend API base URL is compiled into the
Vercel build, so redeploy Vercel after changing `REACT_APP_BACKEND_URL`. Keep
`AUTH_JWT_SECRET` and `GROQ_API_KEY` only in Render. Email verification,
password recovery, and sign-up rate limiting are not implemented yet.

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
- Owner login is single-account protection, not per-user authorization or data
  isolation. CIRCUIT has not undergone a formal security, privacy, or
  production-readiness review.
- Do not expose this application publicly as-is, connect it to machine-control
  systems, or use its output for safety-critical decisions.

## Project documentation

- [Architecture](./ARCHITECTURE.md)
