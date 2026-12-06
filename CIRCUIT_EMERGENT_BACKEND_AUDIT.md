# CIRCUIT Emergent Backend Audit

**Audit scope:** `/app/backend`, Emergent startup metadata, and the frontend API client/type mirror (read-only). No frontend files were modified. Environment files and database credentials were not inspected or disclosed. No MongoDB writes or production-data access were performed.

## Architecture and existing capabilities

- FastAPI is assembled in `backend/main.py`; its lifespan creates the local file-storage directory, initializes MongoDB indexes, loads the synthetic seed, and closes the Motor client on shutdown. `backend/server.py` re-exports the app for the hosted supervisor.
- Configuration is loaded in `backend/app/core/config.py`. It currently requires `MONGO_URL`, `DB_NAME`, and `STORAGE_DIR`; there is no database-backend selector. Mongo persistence is centralized for client/index setup in `backend/app/core/db.py`, but application persistence is **not** behind a repository abstraction: route and service code directly uses Mongo collection methods throughout 14 service/seed modules.
- The database module declares 19 collections covering assets, sensor series, datasets and versions, quality/transformation records, anomalies, maintenance, evidence, hypotheses, investigations, reports, metadata, detection runs/scores, RCA, scenarios, reviews, and ledger records. Mongo indexes provide selected unique IDs and lookup/sort indexes. There are no database-enforced relationships or foreign keys.
- Pydantic contracts in `backend/app/contracts/` serialize persisted documents to JSON-compatible dictionaries. The data includes nested objects and arrays, timezone-aware timestamps, source references, SHA-256 fingerprints, and version relationships. Sensor samples and uploaded CSVs are stored as files/arrays rather than needing to be embedded as database blobs.
- CSV ingestion stores raw files under `STORAGE_DIR/datasets/<dataset-id>/`, calculates a SHA-256, records version/quality/transformation metadata, and supports adding versions to uploaded datasets. The quality profile reports parse/missing/duplicate checks, but the upload route does not reject a CSV solely because a quality check is marked `fail`; preprocessing separately rejects missing timestamps or numeric sensor columns.
- Preprocessing normalizes timestamps to UTC, coerces numeric channels, sorts and averages duplicate timestamps, interpolates bounded gaps, and supports trailing median smoothing with lineage.
- Detection is implemented in `backend/app/analytics/detectors.py`: Robust Z-score uses a median/MAD-derived scale with fallback scales; Isolation Forest is seeded and fitted on the chronological baseline. Shutdown states are separated from fault scoring. Anomaly runs, intervals, and score series are persisted by the API.
- RCA is implemented in `backend/app/analytics/rca.py` and `backend/app/services/rca.py`: sklearn TF-IDF unigram/bigram retrieval over case evidence and asset maintenance records, temporal/scoping rules, engineering symptom rules, contradiction penalties, ranked hypotheses, source hashes and resolvable citations. It is deterministic and does not use an LLM for RCA scoring. Separate agent-review routes can call an LLM; this audit did not execute those routes.
- The application also contains ledger, replay, counterfactual, review, and rank-stability services. Planned modules are status-only. The seed loader is versioned/idempotent in ordinary startup, but forced reload performs multiple deletes and inserts without a Mongo transaction.
- The pre-existing ledger GET/verify handlers call `_seal()` and can append ledger rows during a read. SQLite mode initializes the synthetic ledger at startup and avoids sealing from GET handlers to meet the read-only verification requirement; Mongo behavior is retained unchanged.
- Existing tests include pure RCA unit tests and external API checks. `test_phase5_ledger_replay_stability.py` directly connects to MongoDB and performs test writes/tampering; it must not be used for SQLite verification or run against production.

## API compatibility reviewed

The read-only frontend client is `frontend/src/lib/api.ts`; its response mirror is `frontend/src/lib/types.ts`. Routes and methods already include health/config, assets and series, dataset upload/detail/series, investigations/evidence, detection runs/intervals, RCA/retrieval/record resolution, and the later ledger/replay/review/counterfactual/stability APIs. Pydantic response models correspond to the frontend's principal request/response types, and errors use the established `{"error":{"code","message","details","request_id"}}` envelope. Future persistence work must retain these existing routes and shapes.

## SQLite feasibility and migration blockers

**Assessment: SQLite is technically suitable for an isolated local/demo database, but it is not a drop-in backend for the current code.** There is no existing SQL persistence layer, and merely changing `get_db()` or adding a SQLite connection would leave Mongo-specific collection operations in routes, services, seed loading, and ingestion. The inspected code has over 100 direct database-operation call sites across 14 modules, including query operators (`$or`, `$regex`, `$in`), array membership, dotted-field access, projections, cursor sorting/limits, upserts, and count operations. SQLite also needs explicit transaction and foreign-key behavior; current workflows insert some related records child-first and rely on application cleanup rather than relational constraints.

Therefore SQLite should only be enabled after introducing and testing a persistence boundary that covers every used operation and preserves the existing collection/document semantics, or after a deliberate service-level repository refactor. A partial adapter or silent fallback would risk data loss, broken ledger integrity, incorrect dataset-version selection, or incompatible API results. SQLite initialization must create/upgrade schema idempotently without resetting records; the seed reset must remain confined to seeded rows. Uploaded raw files should remain in file storage, not be copied into SQLite.

MongoDB mode must remain the default unless an explicit backend setting selects SQLite. SQLite must use its own isolated database path and never import, copy, or write Atlas data. SQLite foreign-key enforcement is feasible but requires accounting for the existing insert order. WAL is suitable for a local file-backed demo when the deployment filesystem supports it.

## Storage and deployment evidence

- `backend/.gitignore` excludes `backend/storage/`; the existing seed CSVs are local workspace files, not tracked deployment artifacts.
- `STORAGE_DIR` is a local filesystem path. The available `.emergent/emergent.yml` contains image/job metadata but no persistent-volume declaration. **Whether Emergent preserves this directory across service restarts/deployments is unverified.** A SQLite file stored there must not be described as durable until restart behavior or a persistent volume is verified.
- No preview/browser session was available from the repository metadata alone; this audit makes no browser-verification claim.

## Audit conclusion

There is a substantial but bounded persistence migration required before SQLite can safely run the complete workflow. The existing analytics and frontend-facing route contracts do not inherently block SQLite; the current Mongo-coupled persistence calls and absent FK/transaction abstraction are the main risks. The SQLite implementation must be tested with a fresh isolated database and must not run the Mongo-backed API integration tests.
