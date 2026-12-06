# CIRCUIT Architecture

## System overview

```text
React + TypeScript + Vite
        │ same-origin /api in Emergent; configured backend URL locally
        ▼
FastAPI routes and Pydantic contracts
        │
        ├── ingestion / data quality
        ├── Robust Z-score + Isolation Forest
        ├── TF-IDF / optional local semantic + hybrid retrieval
        ├── deterministic RCA and evidence references
        ├── reviews, counterfactuals, ledger, replay, stability, reports
        └── synthetic Fault Injection Lab (in-memory evaluation)
        │
        ▼
Persistence selector
   ├── MongoDB via Motor (default; requires MONGO_URL and DB_NAME)
   └── SQLite (only with DATABASE_BACKEND=sqlite)
```

The frontend API client uses the existing `/api` contract. Emergent preview hosts use same-origin relative URLs; local development can set `REACT_APP_BACKEND_URL`. API request/response types live in `frontend/src/lib/types.ts`; FastAPI routes are mounted under `/api`.

## Backend lifecycle

`backend/main.py` creates the FastAPI application and mounts route modules. At startup it creates the configured storage directory, ensures database indexes/schema, and loads the deterministic synthetic seed if its version marker requires it. SQLite mode also initializes the seeded evidence ledger. On normal startup with the same seed version, the seed loader is idempotent. A seed-version change or explicit reset can replace the seed-owned synthetic records; it does not migrate or erase arbitrary user records.

The backend configuration is loaded from environment variables, with `backend/.env` loaded by `python-dotenv` when present. `DATABASE_BACKEND` defaults to `mongodb`; SQLite is never selected as a silent Mongo fallback. MongoDB credentials are not required or read into the SQLite client path.

## SQLite demo persistence model

SQLite is an adapter for the existing collection-oriented service layer, not a fully normalized production schema:

- `records(collection, record_key, payload)` stores JSON-valid documents with a composite primary key. Stable IDs are selected from existing record IDs; sensor series use asset/dataset/sensor keys.
- `record_relations(child_collection, child_key, parent_collection, parent_key)` records supported ownership/reference edges and uses foreign keys. Parent deletion is restricted while related records exist; deleting a child cascades its relation rows.
- Collections cover the records used by the application, including assets, sensor series, datasets and versions, quality/transformation records, maintenance, evidence, cases, hypotheses, detection runs/scores, anomaly intervals, RCA, reviews, counterfactual scenarios, reports, ledger records, and system metadata.
- JSON documents preserve API payloads and existing provenance fields, hashes, IDs, and timestamps. Raw CSV bytes remain in file storage; SQLite stores dataset metadata and version information.
- Schema initialization uses `CREATE TABLE/INDEX IF NOT EXISTS`, rejects a schema version newer than supported, enables foreign keys and WAL, and does not reset user data. Writes use parameterized SQL and explicit transactions; SQLite matching/projection is implemented by the compatibility adapter.

SQLite is intended for local/demo and isolated tests. Queries load collection documents and apply Mongo-like filters in Python, so it is not intended for high-volume workloads.

## Analysis and integrity flow

CSV ingestion validates columns and values, profiles and normalizes timestamps, associates an asset/dataset version, and persists the source file plus metadata. Detection uses actual uploaded sensor series. RCA retrieves source evidence within applicable asset, dataset-version, and time boundaries, then applies deterministic engineering rules; citations retain evidence references and provenance. The evidence ledger records hash-linked entries and verification checks the chain. Replay computes a retrospective view and does not represent a live prediction. Rank stability reports ranking under tested perturbations; it is not a probability.

The Fault Injection Lab creates reproducible synthetic signals in memory and calls the same production detector implementations. It does not create stored datasets, RCA evidence, or ledger entries. PDF reports are generated on demand from the stored JSON report snapshot.

## Safety and deployment boundary

The pytest suite selects temporary SQLite and blocks socket/DNS access. Legacy live-service scripts are disabled/refuse execution. The hosted preview API was unresponsive during the last read-only smoke check, so its live database selection and data path were not verified.

This build has no authentication or authorization layer and has not undergone a production security review. Do not expose it publicly, connect it to operational control systems, or interpret its rankings as safety decisions.
