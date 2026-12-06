# CIRCUIT Emergent Phase 2 Report

**Verification date:** 2026-12-06
**Scope:** Reproducible synthetic compressor workflow, maintenance/inspection ingestion, locally embedded hybrid evidence retrieval, deterministic RCA/citations, SQLite persistence, and the active Emergent preview.

## Executive summary

**Phase 2 readiness: PASS for the implemented Phase 2 scope in this workspace; NOT a production-readiness claim.**

The real source of truth was `/app`. The running application was explicitly configured to SQLite and remained healthy. The frontend source/design was not changed in this Phase 2 work. An isolated SQLite HTTP test completed upload through RCA, and a real-browser test uploaded the synthetic 433-row compressor dataset, ran Robust Z, and rendered persisted RCA findings. The live preview also served the dataset after it was versioned.

The initial live request during model cold-start exceeded the preview proxy's 60-second timeout. Retrieval now warms the local embedding model asynchronously: the first request responds immediately with a clearly reported TF-IDF fallback; requests after warm-up perform hybrid retrieval. The original RCA request did eventually persist; after warm-up, a new live RCA completed in under one second. No paid LLM API or MongoDB was accessed.

## Architecture and implementation

- FastAPI routers persist through the existing collection-style database interface. SQLite is chosen explicitly by `DATABASE_BACKEND=sqlite`; the MongoDB adapter and configuration remain intact and MongoDB remains the code default.
- The SQLite adapter persists JSON-compatible records and relationships in SQLite, uses WAL, transactions, parameterized operations, foreign-key checks, and a safe idempotent schema. Raw sensor CSVs remain in file storage rather than being copied into SQLite.
- `backend/app/analytics/hybrid_rag.py` adds local Sentence Transformer semantic scores, the existing TF-IDF scores, reciprocal-rank fusion, source deduplication, and retrieval metadata (method, ranks, similarities, timing, hashes, source IDs, dataset version, and temporal weights). Corpus embeddings are cached in a bounded in-memory LRU.
- The local model is `sentence-transformers/all-MiniLM-L6-v2`. The app uses CPU-only PyTorch (`2.15.0+cpu`), not CUDA. A real semantic paraphrase query returned the relevant low-viscosity record as the top result (cosine similarity `0.3753`).
- Cold-start retrieval returns lexical results immediately while the model loads in a background worker; the response and RCA warnings explicitly identify the TF-IDF fallback. Once warm, retrieval used both TF-IDF and semantic rankings. If initialization fails, the same visible fallback is used.
- RCA hard-filters records before either retrieval method ranks them: sensor evidence must match the selected dataset, maintenance/inspection evidence must match the asset and any explicit case/version association, and dated records must not occur after the investigation reference time. With a cutoff, undated material is excluded because its historical eligibility cannot be established.
- The deterministic RCA scoring formula was not changed. Retrieved semantic/hybrid records may be cited as `related`; they are not silently promoted to support or contradiction. Existing engineering rules still classify those polarities.
- Maintenance and inspection ingestion are provided by `POST /api/assets/{asset_id}/maintenance` and `/api/assets/{asset_id}/inspections`. Requests require timezone-aware `performed_at`; endpoints validate record type and asset/case/version relationships. SQLite persists linked foreign-key relationships.
- `backend/app/seed/phase2_synthetic.py` generates 433 deterministic C-201 telemetry rows with gradual pre-trip degradation and a post-trip shutdown. Separate fixture files hold records and test-only ground truth; the ground-truth file is not passed into detection, retrieval, or RCA.

## Files changed for Phase 2

- `CIRCUIT_EMERGENT_PHASE2_AUDIT.md` — pre-implementation matrix plus verified post-implementation status.
- `backend/app/analytics/hybrid_rag.py` — semantic/hybrid retrieval, cache, non-blocking warm-up and explicit fallback.
- `backend/app/services/rca.py` — strict historical/version scoping and retrieval warning propagation.
- `backend/app/analytics/rca.py` — related citations for semantic/hybrid retrieval without changing scores.
- `backend/app/contracts/rca.py` — retrieval metadata response contracts.
- `backend/app/contracts/assets.py`, `backend/app/services/assets.py` — validated maintenance/inspection input and routes.
- `backend/app/core/sqlite.py`, `backend/app/core/db.py` — persistence of maintenance case/version relationships and Mongo indexes.
- `backend/app/seed/phase2_synthetic.py` — deterministic telemetry generator.
- `backend/tests/fixtures/phase2_records.json`, `backend/tests/fixtures/phase2_ground_truth.json` — evidence corpus and isolated expected results.
- `backend/tests/test_phase2_hybrid.py`, `backend/tests/test_phase2_api_integration.py` — scoped retrieval, contracts, citations, detection, and end-to-end regression coverage.
- `backend/requirements.txt` — CPU PyTorch/Sentence Transformer dependency pins.

No frontend source, styling, layout, navigation, or design file was changed for Phase 2. The worktree also contains frontend diffs from earlier preview-fix work; those were not edited in this phase.

## Feature and workflow verification

### Backend tests

**PASS —** `cd backend && python -m pytest -q tests/test_phase2_hybrid.py tests/test_phase2_api_integration.py tests/test_rca_phase3.py tests/test_sqlite_persistence.py tests/test_detection_engine.py tests/test_csv_profile.py`

Result: **29 passed**. The suites cover:

- TF-IDF/semantic rank fusion, source deduplication, visible fallback, and background cold-start.
- Exact asset/version/cutoff filtering, including future, undated, other-asset, and other-version records.
- Timezone requirements and persisted SQLite asset/case/version relationships.
- A complete FastAPI HTTP workflow using an isolated temporary SQLite database: health/config, CSV v1 and v2, maintenance and inspection ingestion, computed Robust Z results, deterministic RCA, TF-IDF retrieval, citation resolution, investigation listing, invalid CSV rejection, and DB close/reopen persistence.
- Existing detector, RCA, CSV profile, and SQLite behavior.

The Mongo-coupled `test_phase5_ledger_replay_stability.py` and API scripts that may write to MongoDB were not run.

### Synthetic compressor and RCA

**PASS —** Robust Z and Isolation Forest were both executed on the generated 433-row input. Each detected pre-trip fault intervals and separated a shutdown interval; post-trip shutdown samples were not scored as ordinary faults.

**PASS —** deterministic RCA was exercised on actual detector output plus synthetic supporting and contradictory records. The held-out manifest confirms the lubrication record as supporting and the inspection as contradictory. Future, other-asset, and other-version fixture records were excluded. The known failure mechanism remains test-only; the test does not provide it to the RCA engine.

**PASS —** semantic retrieval was executed against a real local model, not just mocked. The query “the oil became too thin to maintain the bearing film” ranked the stored low-viscosity maintenance record above unrelated paint/enclosure evidence. Initial CPU model load took about 77 seconds; this motivated the non-blocking warm-up/fallback behavior.

### Live Emergent preview

**PASS —** live preview homepage and `/api/health` returned successfully; `/api/system/config` reported `SQLite` and `circuit_demo.sqlite3`. Backend process manager reported the existing backend service running. Only the already-running backend/frontend services were used; no duplicate server was started.

**PASS —** actual browser navigation through Dashboard, Assets, Ingestion, and Investigations rendered data. Assets showed six seeded assets; Ingestion showed the existing datasets; Investigations showed the stored cases. Dashboard showed populated metrics, latest anomalies, case list, and activity. Browser page-error inspection returned no uncaught errors; console output contained Vite/React informational messages only.

**PASS —** browser-uploaded synthetic dataset `DS-01E63180` linked to C-201 and persisted as a 433-row v1. The browser-triggered detector run was `RUN-AF9393E3`: 433 rows, three pre-trip fault intervals, one separate post-trip shutdown interval, and 154 flagged points. A post-trip shutdown interval was not classified as a fault.

**PASS —** synthetic maintenance and inspection records `MR-P2LIVE-LUBE-001` and `MR-P2LIVE-INSP-002` were ingested against `DS-01E63180-v1`. RCA `RCA-0C0EDE52` persisted and rendered after refresh. Hybrid metrics reported five indexed documents, returned stored citations, and no retrieval warning after model warm-up. Lubricant-viscosity signature ranked first (`0.7596`), followed by bearing degradation (`0.6676`). The inspection was cited as contradictory; retrieved records not classified by engineering rules remained related context. The live analysis correctly warns that no root causes were recorded for this dataset, so these are failure-mode signatures rather than confirmed root causes.

**PASS —** a new v2 of the live synthetic dataset was created through the running SQLite API and read through the public preview API. Both versions contain 433 rows and have identical SHA-256 hashes. The attempted *second browser file-picker upload* did not complete because the browser staged the file as `0 KB` and reported a network error; no v2 was written by that attempt. Version creation was then verified through the active application API (`201`) and public preview read (`200`). The original browser upload and detector/RCA interactions completed successfully.

**PASS —** after the cold-start adjustment, public preview hybrid retrieval returned a quick TF-IDF fallback while the model warmed, then real hybrid rankings once warm. A post-warm live RCA POST returned HTTP `201` in under one second. (The first pre-fix cold request exceeded the 60-second preview proxy and returned `502`, although the backend eventually persisted the result; this is the failure that the warm-up behavior prevents.)

**PASS —** live API citations for both synthetic maintenance records and the detector interval resolved to stored records with content hashes.

### Existing advanced flows, no paid calls

- **PASS — Investigator:** deterministic review returned `201`, stored six statements, and validated nine citations. No LLM mode or paid API was invoked.
- **PASS — Counterfactual:** disabled the synthetic support record and recomputed from actual inputs; response was `200` and matched the stored baseline before the exclusion.
- **PASS — Rank Stability:** 20 deterministic perturbation trials returned `200`; response labels frequencies as ranking robustness, not correctness probabilities.
- **PASS — Evidence Ledger:** verification returned `VERIFIED` for 12 entries. Before/after verification retained the same count/state, confirming these SQLite ledger reads did not append records.
- **PASS — Incident Replay:** bundle and historical snapshot returned `200`; snapshot exposed five records and hid seven future records at the selected playhead.
- **PASS — Citation integrity:** three live synthetic record IDs resolved and included hashes.

## API compatibility and safety

- Existing frontend contracts and API routes used for upload, datasets, anomaly runs, RCA, retrieval, investigations, and citation resolution remain compatible. Retrieval metadata was additive; no frontend changes were required.
- Invalid CSV without a timestamp column returned the existing structured `422` error (`no_timestamp_column`) in isolated end-to-end testing.
- SQLite mode was explicitly configured; the runtime did not silently fall back to MongoDB.
- All Phase 2 HTTP integration tests used an isolated temporary SQLite DB. Live preview writes were clearly synthetic and made only to SQLite: one named dataset with two versions, one detector run, two maintenance/inspection records, RCA, and a deterministic review. Existing uploaded datasets and seeded data were not reset or overwritten.
- No production MongoDB connection or write was performed. No paid LLM API was called.
- No destructive schema reset or automatic production-data migration was introduced.

## Remaining gaps and limitations

- **NOT TESTED —** persistence across Emergent container teardown/redeployment. Local SQLite close/reopen durability passed; platform volume persistence is deployment-specific.
- **NOT TESTED —** fresh-browser v2 file-picker upload; the browser staged an empty file on the second attempt. API version creation and public-preview retrieval passed.
- **NOT TESTED —** full test modules that directly target MongoDB; they were intentionally skipped to avoid unsafe writes.
- **PARTIAL / OUT OF SCOPE —** the repository still lacks Phase 8 report generation/export and executable Fault Injection Lab behavior. These are not simulated as complete.
- **LIMITATION —** CPU semantic-model cold load is slow. Requests remain available via an explicit TF-IDF fallback while warming; after a container restart the embedding cache/model may need warming again.
- **LIMITATION —** RCA results remain deterministic evidence-fit rankings and signature findings, not proof of cause. The live synthetic dataset has no candidate-cause records; its response says so.

## Verdict

**PASS —** the Phase 2 backend implementation, isolated SQLite workflow, real local semantic retrieval, and the basic live preview workflow were executed and verified.
**NOT TESTED —** platform redeploy persistence and MongoDB-specific integrations.
**No production-readiness claim is made.**
