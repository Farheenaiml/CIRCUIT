# CIRCUIT Emergent SQLite Phase 1 Report

## Summary verdict

**PASS — Executed and verified:** SQLite demo mode starts in isolation and supports the tested dataset, detection, evidence retrieval, RCA, and investigation APIs without frontend changes or MongoDB access.

**BLOCKED — Production readiness:** Emergent persistent-volume behavior and an actual preview/browser session were unavailable for verification. This is a local/demo persistence option, not a production-readiness claim.

## Existing backend architecture

- FastAPI routes are organized in `backend/app/services/`; Pydantic response contracts remain in `backend/app/contracts/`.
- The existing default is MongoDB through Motor. Prior to this work, all service reads/writes were expressed as Mongo collection operations rather than a repository interface.
- CSV files are persisted in local `STORAGE_DIR`; dataset versions, quality/transformation records, anomaly runs, evidence, investigations, and RCA results are database documents.
- Robust Z-score, Isolation Forest, timestamp preprocessing, TF-IDF retrieval, and deterministic rule-based RCA were already implemented. Their scoring and response contracts were not replaced.
- The detailed pre-migration assessment and blockers are documented in [CIRCUIT_EMERGENT_BACKEND_AUDIT.md](/app/CIRCUIT_EMERGENT_BACKEND_AUDIT.md).

## SQLite feasibility and implementation

**PASS — Feasible for isolated local/demo use.** SQLite supports the required JSON-shaped records and local file persistence, but the Mongo-specific service interface made a direct connection swap unsafe. A bounded collection-compatible persistence boundary was added; the APIs and their schemas were retained.

- `DATABASE_BACKEND` accepts `mongodb` or `sqlite`; it defaults to `mongodb`. MongoDB mode still uses Motor and requires `MONGO_URL` and `DB_NAME`. SQLite does not construct a Motor client and does not import or copy MongoDB records.
- `SQLITE_DATABASE_PATH` defaults to `storage/circuit_demo.sqlite3`, resolved from `backend/` when relative. SQLite schema creation is idempotent and versioned; newer unsupported schema versions fail explicitly rather than being reset.
- Records are stored as JSON payloads in a collection-keyed SQLite document table. A separate relationship table uses enabled SQLite foreign keys for dataset/version and other defined record relationships. Mutations use parameterized SQL; transactional write groups and deferred foreign keys cover current insert order.
- WAL mode and a busy timeout are enabled. Uploaded raw CSV files remain in `STORAGE_DIR` and are not embedded in SQLite.
- SQLite queries support the Mongo-like subset used by this application (equality, array membership, `$in`/`$or`, regex/options, projections, sorting, limits, and `$set`). Unsupported query/update operators raise explicit errors.
- SQLite seed records are initialized from the existing deterministic synthetic generator. SQLite seeds its ledger at application startup so SQLite ledger GET/verify endpoints do not append rows. Existing Mongo ledger behavior is unchanged.
- The existing `backend/.gitignore` already excludes `backend/storage/`, including SQLite files and WAL sidecars.

## Files changed

- Added [backend/app/core/sqlite.py](/app/backend/app/core/sqlite.py), [backend/tests/test_sqlite_persistence.py](/app/backend/tests/test_sqlite_persistence.py), [backend/tests/test_detection_engine.py](/app/backend/tests/test_detection_engine.py), [backend/tests/test_csv_profile.py](/app/backend/tests/test_csv_profile.py), [backend/.env.example](/app/backend/.env.example), and this report.
- Updated [backend/app/core/config.py](/app/backend/app/core/config.py), [backend/app/core/db.py](/app/backend/app/core/db.py), [backend/main.py](/app/backend/main.py), [backend/app/seed/loader.py](/app/backend/app/seed/loader.py), [backend/app/services/system.py](/app/backend/app/services/system.py), [backend/app/services/ingestion.py](/app/backend/app/services/ingestion.py), [backend/app/services/anomaly.py](/app/backend/app/services/anomaly.py), [backend/app/services/ledger.py](/app/backend/app/services/ledger.py), and [README.md](/app/README.md).
- No frontend files were modified.

## Database schema and integrity

- SQLite schema: `records(collection, record_key, payload)` plus `record_relations(child_collection, child_key, parent_collection, parent_key)`. JSON payloads preserve the existing record identifiers, nested source/provenance fields, timestamps, hashes, dataset versions, investigation data, and analysis results.
- Foreign keys cover series/maintenance/case-to-asset, case-to-dataset, dataset-version-to-dataset, quality/transformation-to-version, evidence/hypothesis-to-case, detection score/interval-to-run, and scenario/review-to-analysis relationships.
- `PRAGMA foreign_keys=ON`, deferred relation checks, and transactions were tested. Uploaded CSV data is file-backed as before.
- No production MongoDB data was accessed or changed; no MongoDB write test was run.

## API compatibility and CSV ingestion

- **PASS — API response compatibility:** Existing routes and Pydantic schemas were retained. Health/config, dataset list/detail/series, assets and regex search, investigation detail, evidence detail, anomaly run/detail/list, RCA list/detail, and dashboard responses were exercised against the existing frontend contract shapes.
- **PASS — CSV upload:** Uploaded the existing synthetic C-201 CSV (433 rows, five sensor columns); the response included quality checks, original filename, SHA-256, file path, and dataset version metadata.
- **PASS — Dataset versioning/isolation:** Added version 2 to the uploaded dataset, confirmed versions 1 and 2 remained separately addressable, and retrieved the requested version-1 series.
- **PASS — Invalid CSV rejection:** A CSV without a timestamp column returned HTTP 422 with the standard error envelope and `no_timestamp_column`.
- **PASS — Timestamp/missing/duplicate handling:** Tests verified UTC conversion from an offset timestamp, invalid timestamp-row dropping, duplicate timestamp averaging, and bounded interpolation. The raw CSV remains unchanged in file storage.

## ML, evidence retrieval, and RCA

- **PASS — Targeted backend tests:** `18 passed` across SQLite persistence, CSV/preprocessing, detector scenarios, and the existing pure RCA unit tests. Mongo-writing Phase 5 API tests were deliberately excluded.
- **PASS — Robust Z-score API run:** `RUN-CCA00FD8` processed 433 rows, flagged 109 points, emitted one pre-trip abnormal interval and a separate post-trip shutdown interval.
- **PASS — Isolation Forest API run:** `RUN-96D7CB1C` processed 433 rows, flagged 110 points, emitted two pre-trip abnormal intervals and a separate post-trip shutdown interval.
- **PASS — Synthetic detector tests:** Both algorithms found the generated pre-trip sensor fault and excluded known post-trip fault scoring; a separate case verified shutdown separation.
- **PASS — TF-IDF retrieval:** Returned stored C-201 evidence and maintenance records, including maintenance record `MR-4471`, with source identifiers and content hashes intact.
- **PASS — Deterministic RCA:** `RCA-9AC5D04B` used computed detector run `RUN-CCA00FD8`, ranked four existing hypotheses, and ranked `HYP-0142-B` first (score `0.9246`, high confidence) with citations to stored evidence. No LLM was used for RCA.

## SQLite end-to-end and persistence tests

- **PASS — Startup/health/config:** Started FastAPI with `DATABASE_BACKEND=sqlite` and an isolated `/tmp` database. Health reported database `ok`; `/system/config` reported SQLite. The Mongo mode selector was also checked in a configuration-only smoke test using a local placeholder URL; no Mongo connection was made.
- **PASS — Investigation workflow persistence:** Dataset, versions, detector run, scores/intervals, RCA, citations, and synthetic seed records were present after restarting the application against the same SQLite file.
- **PASS — Ledger integrity/read behavior:** Startup produced a 12-entry synthetic ledger with all 12 entries `VERIFIED`. GET and verify returned the same state, and a read-only SQL count remained 12 before and after both GET requests.
- **PASS — SQLite safety checks:** Isolated tests verified foreign-key rejection for an orphaned dataset version, transaction rollback, Mongo-style query behavior, and no foreign-key violations for valid sample records.
- **PASS — Git exclusion:** The default SQLite file and its `-wal`/`-shm` sidecars are ignored by the existing storage rule.

## Browser preview and persistence limitations

- **BLOCKED — Browser preview:** No published Emergent preview URL or running Vite preview was available from the workspace metadata; frontend dependencies were not present. Browser interactions were not executed, so no browser PASS is claimed. API workflows were exercised directly with HTTP requests.
- **BLOCKED — Emergent disk durability:** SQLite data persisted across a local application-process restart using the same `/tmp` file. `.emergent/emergent.yml` contains no persistent-volume declaration, so durability across hosted restarts, redeploys, or rescheduling is unverified.
- **NOT TESTED — Full MongoDB regression suite:** Not run because one existing suite directly mutates Mongo records and restores them, and no Mongo writes were permitted.
- **NOT TESTED — Full frontend build or browser regression:** No frontend file was changed, and a preview/browser build was unavailable.

## Remaining blockers and readiness

- Configure a durable mounted volume for `SQLITE_DATABASE_PATH` and `STORAGE_DIR` before relying on data across Emergent redeployments.
- Run a real Emergent preview/browser verification when one is available.
- The SQLite collection adapter is intended for bounded demo/local data. It evaluates document filters in application memory and is not a replacement for MongoDB's production scaling, index, or concurrency characteristics.
- Existing MongoDB support remains the default. SQLite mode is explicit, isolated, and unconnected to Atlas. **Phase 1 is verified for the exercised SQLite demo workflow only; production readiness is not established.**
