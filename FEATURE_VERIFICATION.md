# CIRCUIT Phase 4 Feature Verification

**Scope:** Isolated backend tests using temporary SQLite, frontend type/build checks, and a read-only smoke check of the existing Emergent preview. No MongoDB access, persistent-preview writes, paid LLM calls, or deployment.

## Executed results

| Check | Result | Evidence / boundary |
|---|---|---|
| Test safety guards | **PASS** | `backend/tests/test_test_safety.py`; full suite includes checks for temporary SQLite and blocked network. |
| Full safe backend suite | **PASS** | 48 passed, 1 quarantined legacy module skipped. Test DB and storage are temporary. |
| End-to-end synthetic API workflow | **PASS** | Isolated SQLite HTTP test covers CSV upload and versioning, asset linking, real detection, deterministic RCA/citations, Investigator/Skeptic reviews, counterfactual, ledger, replay, stability, JSON/PDF, invalid CSV, and persistence after database reopen. |
| Backend-measured execution times | **PASS** | One isolated run measured preprocessing 4.984 ms, detection 1.244 ms, detector total 7.813 ms, RCA input preparation 14.595 ms, retrieval 5.980 ms, RCA scoring 6.733 ms, and total RCA backend analysis 21.481 ms. This run's retrieval was the test's intentional TF-IDF fallback; total excludes persistence. Values are one-run samples, not performance guarantees. |
| Robust Z-score / Isolation Forest | **PASS** | Synthetic known-fault tests exercise both production detectors and verify post-trip recovery rows are excluded from fault intervals. |
| Fault Injection Lab | **PASS** | Four reproducible synthetic fault types run through both real detectors in memory; focused tests verify computed outputs. No records are persisted. |
| Three-mode Hybrid RAG challenge set | **PASS** | Actual cached Sentence Transformer executed against temporary SQLite records; 15 synthetic keyword, semantic, contradiction, and filter queries. TF-IDF R@3/R@5/MRR 0.9333/0.9333/0.9000; Semantic 1.0000/1.0000/0.8667; Hybrid 1.0000/1.0000/0.9000. No fallback, leakage, or citation-integrity failures. See `CIRCUIT_HYBRID_RAG_BENCHMARK.md`. |
| PDF export | **PASS** | PDF renderer and report download covered by isolated API tests; PDF is rendered from the stored JSON snapshot. |
| Frontend TypeScript check | **PASS** | `yarn typecheck`. |
| Frontend production build | **PASS** | `yarn build`. No frontend redesign was performed. |
| UTC timestamp consistency | **PASS** | Shared date formatting now includes year and explicit UTC; naive ISO timestamps are interpreted as UTC. Chart axes and timeline ticks are labeled UTC. Original synthetic incident timestamps are unchanged. |
| Emergent preview route smoke | **PASS** | Read-only browser checks rendered the homepage, Dashboard, Assets, Ingestion, Investigations, investigation workspace, Replay, Ledger, Fault Injection Lab, and Reports with their expected headings/content. |
| Isolated navigation and data workflow | **PASS** | A separate browser session opened SQLite-backed Dashboard, Assets, Ingestion, Investigations, Benchmark, Reports, and Settings. It uploaded a valid synthetic CSV, confirmed dataset persistence/detail, rejected an invalid CSV with a visible error, and ran Robust Z-score. |
| Emergent preview API/data availability | **PASS** | Browser network inspection observed HTTP 200 for `/api/health`, `/api/assets`, `/api/dashboard/summary`, `/api/investigations`, `/api/ingestion/datasets`, `/api/reports`, `/api/replay/INV-2026-0142`, and `/api/ledger/INV-2026-0142`. |
| Emergent preview database mode | **PASS** | Read-only `/api/system/config` from the browser returned HTTP 200 and `database_engine: SQLite`. The database file path was not exposed or verified. |
| Existing preview RCA timing display | **PASS** | The stored seeded RCA analysis has empty `execution_metrics`; the UI displays “Not recorded” rather than inventing times. A new preview analysis was not created, so dynamic preview timings were not tested. |
| Preview runtime errors | **PASS** | No browser page errors or application console errors were observed on checked Dashboard, Ingestion, Reports, Replay, Ledger, and Fault Injection Lab routes. |
| Full browser write workflow | **NOT TESTED** | This pass was read-only; no upload, analysis, report generation, or other persistent-preview mutation was attempted. |
| Real industrial dataset evaluation | **BLOCKED** | NASA C-MAPSS catalog had no downloadable resource and marked the dataset non-public. No files were downloaded; see `CIRCUIT_REAL_DATASET_EVALUATION_PLAN.md`. |

## Workflow coverage from the isolated HTTP test

The test uses a reproducible synthetic C-201 compressor incident and temporary SQLite:

1. Upload valid CSV, validate its dataset metadata, asset association, and version.
2. Upload another version and confirm the earlier version remains addressable.
3. Run anomaly detection on uploaded sensor data and retrieve maintenance evidence.
4. Generate deterministic RCA and resolve evidence citations.
5. Create deterministic Investigator and Skeptic reviews.
6. Evaluate/save a counterfactual and verify rejection/acceptance behavior.
7. Seal and verify ledger entries; exercise read-only ledger paths.
8. Recompute replay, rank stability, and JSON/PDF report downloads.
9. Reject malformed CSV with a useful client error.
10. Reopen the temporary SQLite database and verify persisted records.

These are API-level executions, not a claim that every interaction was exercised in a browser.

## Retrieval evaluation detail

The 15-query challenge is synthetic and small. Its ground-truth references are test-only and are not passed to the retriever. The cached Sentence Transformer model executed for every semantic and hybrid query with zero fallback. Metrics are a smoke/quality baseline, not evidence of industrial generalization; see [CIRCUIT_HYBRID_RAG_BENCHMARK.md](./CIRCUIT_HYBRID_RAG_BENCHMARK.md) for per-method scores and measured latency.

## Browser smoke details

Read-only browsing used the configured private hosted preview. The homepage, Dashboard, Assets, Ingestion, Investigations, seeded investigation workspace, Replay, Ledger, Fault Injection Lab, and Reports rendered. Same-origin API calls returned HTTP 200, including health, datasets, assets, reports, replay, and ledger requests; `/api/system/config` reported SQLite. The existing stored seeded analysis returned empty execution metrics and the UI showed “Not recorded.” No browser page errors or application console errors were observed on checked routes. Direct shell HTTP requests to the preview returned 403, so the browser's same-origin results are the basis for the preview checks. No upload, analysis, report generation, ledger seal, or other app mutation was attempted.

## Safety and readiness

- Tests are isolated from MongoDB and public preview writes through temporary SQLite and a network-deny guard.
- No production MongoDB records were read or modified.
- No public deployment occurred.
- **Phase 4 verification status:** backend and frontend local checks pass, and the read-only preview smoke check confirms the UI/API and SQLite mode. Full browser write-through, persistent-volume behavior, and real-data evaluation remain unverified or blocked. **Not production-ready.**
