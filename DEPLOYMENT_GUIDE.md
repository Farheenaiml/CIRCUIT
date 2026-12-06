# CIRCUIT Local Demo and Deployment Guide

## Status and scope

This guide covers a local, isolated SQLite demo only. It does not authorize or describe a production deployment. CIRCUIT is a research/demo application, has no application authentication layer, and must not be exposed to the public internet or used for machine control or safety decisions.

The last read-only Emergent preview check showed that the frontend shells loaded but `/api/health` timed out and the UI reported the API offline. The preview's active backend mode could not be confirmed. Do not restart, reconfigure, or write to the persistent preview as part of this guide.

## Local isolated SQLite run

Use Python 3.11+, Node.js 18+, and a clean local environment. Do not copy production MongoDB configuration into this process.

### 1. Start the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

DATABASE_BACKEND=sqlite \
SQLITE_DATABASE_PATH=/tmp/circuit-demo.sqlite3 \
STORAGE_DIR=/tmp/circuit-demo-storage \
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Environment values are read by the backend configuration; `backend/.env` is also loaded if present. Explicit environment variables take precedence. `DATABASE_BACKEND=sqlite` prevents the Mongo client from being selected. `STORAGE_DIR` is required. The seed contains synthetic data and loads idempotently; if the seed version changes or a reset is explicitly requested, the seed-owned synthetic records can be replaced. Do not use this sample configuration against a persistent preview database.

Confirm readiness before opening the UI:

```bash
curl --fail http://127.0.0.1:8000/api/health
curl --fail http://127.0.0.1:8000/api/system/config
```

Confirm `database_backend` is `sqlite`. API docs are available at `http://127.0.0.1:8000/api/docs`.

### 2. Start the frontend

In another terminal:

```bash
cd frontend
yarn install --frozen-lockfile
REACT_APP_BACKEND_URL=http://127.0.0.1:8000 yarn dev --host 127.0.0.1
```

Open the local Vite URL printed in the terminal. The local backend must permit that origin in `CORS_ORIGINS` if it differs from the configured default.

### 3. Run isolated tests and builds

```bash
cd backend
python -m pytest -q

cd ../frontend
yarn typecheck
yarn build
```

The backend test configuration requires temporary SQLite and blocks network access. Do not override that safety setup to point at MongoDB or the Emergent preview.

## Configuration reference

| Variable | Purpose |
|---|---|
| `DATABASE_BACKEND` | `mongodb` (default) or explicit `sqlite`. Invalid values fail startup. |
| `SQLITE_DATABASE_PATH` | SQLite database file. Relative paths resolve under `backend/`; default is `backend/storage/circuit_demo.sqlite3`. |
| `STORAGE_DIR` | Required directory for uploaded CSVs and report artifacts. |
| `MONGO_URL`, `DB_NAME` | Required only when MongoDB is explicitly selected. Never use for isolated tests. |
| `CORS_ORIGINS` | Comma-separated allowed browser origins. |
| `MAX_UPLOAD_MB` | Maximum upload size; defaults to 50 MB. |
| `REACT_APP_BACKEND_URL` | Frontend's local API base URL, without `/api`; preview hostnames use same-origin `/api`. |

`backend/storage/` is Git-ignored. Keep environment files, uploaded records, generated reports, and database files out of source control.

## Persistent-volume considerations

SQLite persistence across process restarts requires both the database file and uploaded-file storage to reside on persistent writable storage. WAL mode creates adjacent `-wal`/`-shm` files while the database is active; mount and back up the directory as a unit and stop the process cleanly before copying it. The current Emergent preview's volume persistence and API health are unverified. Do not infer persistence from local tests.

## Before any public deployment

Do not deploy based on this guide. A separate approved release effort must at minimum:

1. Add and independently review authentication, authorization, CSRF/CORS policy, rate limiting, and secret handling.
2. Conduct a security and privacy review, dependency/license review, and threat model.
3. Define production data lifecycle, backup, restore, encryption, observability, incident response, and retention.
4. Validate performance, concurrency, migration/rollback, and recovery on the selected database and storage service.
5. Verify the actual target deployment's health, API proxy, persistent volumes, and frontend asset version.
6. Obtain explicit owner approval before modifying or deploying the persistent Emergent preview.

No public deployment, preview restart, production MongoDB access, or production-readiness assessment was performed for this verification build.
