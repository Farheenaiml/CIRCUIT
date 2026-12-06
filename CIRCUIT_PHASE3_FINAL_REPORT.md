# CIRCUIT Phase 3 Final Report

## Summary and readiness verdict

Phase 3 adds integrity-checked evidence ledger behavior, version-pinned counterfactual and stability evaluation, time-scoped replay with retrospective RCA, stored JSON investigation reports, and a reproducible retrieval-evaluation utility.

**Verdict: PARTIAL — Phase 3 code and isolated SQLite checks passed, and the retrospective replay control was exercised in the Emergent preview. This is not a production-readiness claim.** The real-dataset protocol is documented separately in [CIRCUIT_REAL_DATASET_EVALUATION_PLAN.md](./CIRCUIT_REAL_DATASET_EVALUATION_PLAN.md). No real industrial dataset was evaluated.

## Architecture and implementation

- FastAPI backend retains the existing MongoDB adapter and supports explicit SQLite selection through the existing database abstraction.
- SQLite persistence uses schema initialization and parameterized operations; Phase 3 regression tests use a per-test temporary database.
- RCA remains deterministic; no LLM is used to generate or override ranking scores.
- Existing React pages and design were retained. Frontend changes add controls to existing Ledger, Replay, Stability, and Reports pages and type/API support for the new backend responses.
- Reporting exports JSON. Reports remain drafts unless citation and ledger integrity checks pass.
- Retrieval evaluation uses a separate synthetic query corpus; it does not add semantic embeddings or Hybrid RAG behavior to the RCA pipeline.

## Key files

- Audit and baseline: [CIRCUIT_PHASE3_AUDIT.md](./CIRCUIT_PHASE3_AUDIT.md)
- Ledger and review integrity: [backend/app/services/ledger.py](./backend/app/services/ledger.py), [backend/app/services/agents.py](./backend/app/services/agents.py), [backend/app/contracts/ledger.py](./backend/app/contracts/ledger.py)
- Version-pinned RCA and counterfactual: [backend/app/services/rca.py](./backend/app/services/rca.py), [backend/app/services/counterfactual.py](./backend/app/services/counterfactual.py), [backend/app/contracts/review.py](./backend/app/contracts/review.py)
- Replay and retrospective RCA: [backend/app/services/replay.py](./backend/app/services/replay.py), [backend/app/contracts/replay.py](./backend/app/contracts/replay.py), [frontend/src/components/replay/IncidentReplay.tsx](./frontend/src/components/replay/IncidentReplay.tsx)
- Stability and report generation: [backend/app/services/stability.py](./backend/app/services/stability.py), [backend/app/services/reporting.py](./backend/app/services/reporting.py), [frontend/src/components/counterfactual/StabilityPanel.tsx](./frontend/src/components/counterfactual/StabilityPanel.tsx), [frontend/src/pages/Reports.tsx](./frontend/src/pages/Reports.tsx)
- Retrieval evaluation and tests: [backend/app/analytics/retrieval_evaluation.py](./backend/app/analytics/retrieval_evaluation.py), [backend/tests/fixtures/phase3_retrieval_queries.json](./backend/tests/fixtures/phase3_retrieval_queries.json), [backend/tests/test_phase3_advanced.py](./backend/tests/test_phase3_advanced.py)

## Feature verification

| Area | Result |
|---|---|
| Ledger reads/reviews do not implicitly seal; explicit sealing and per-record hash/sequence checks | PASS — Covered by isolated SQLite tests. |
| Counterfactual input validation and dataset-version pinning | PASS — Covered by isolated SQLite tests. |
| Replay dataset-version and time scoping; retrospective RCA at playhead | PASS — Covered by isolated SQLite tests and preview UI interaction. |
| Stability ranking sensitivity label | PASS — Covered by isolated tests; threshold is a fraction of tested perturbations, not probability of correctness. |
| JSON report creation/download and fail-closed verification | PASS — Covered by isolated API tests; no report was generated in the persistent preview database. |
| Retrieval evaluation | PASS — Executed on 3 eligible synthetic queries; results are reported below. |
| Real industrial dataset performance | NOT TESTED — No dataset provenance/license review or real-data evaluation was performed. |

### Synthetic retrieval result

| Retriever | Recall@3 | Recall@5 | MRR |
|---|---:|---:|---:|
| TF-IDF | 0.6667 | 0.6667 | 0.6667 |
| Semantic | 1.0000 | 1.0000 | 0.8333 |
| Hybrid | 1.0000 | 1.0000 | 0.8333 |

No fallback queries or measured temporal leakage occurred. The three-query synthetic sample is too small to support claims about industrial data.

## Automated checks

- **PASS** — `cd backend && /tmp/circuit-phase3-venv/bin/python -m pytest tests/test_phase3_advanced.py tests/test_rca_phase3.py tests/test_detection_engine.py tests/test_csv_profile.py tests/test_sqlite_persistence.py tests/test_phase2_hybrid.py -q`: 35 passed, 2 Starlette/httpx deprecation warnings. Phase 3 tests use isolated temporary SQLite databases.
- **PASS** — `cd frontend && yarn build`: TypeScript check and Vite production build completed.
- **FAIL / validation caveat** — An initial test invocation from the repository root used incorrect test paths and failed to import `app`; it was rerun from `backend/` as above.
- **FAIL / unsafe legacy-suite attempt** — `backend/tests/test_phase5_ledger_replay_stability.py` is not an isolated SQLite suite. It loads environment configuration, directly connects to a `MONGO_URL` whose configured host string was `localhost`, and calls the configured preview API. Four assertions failed and ten tests passed in that attempt. Its tamper fixture restores the original evidence document and removes its temporary probe in `finally`; those tests compare against a different Mongo-backed state than the active SQLite preview. The API tests also issued two deterministic review POSTs; the endpoint persists reviews, so these may have added two review records to the preview SQLite database. Their IDs were not captured, and no cleanup was attempted because it could delete unrelated user data. The local host string does not prove the Mongo service was isolated, so treat this as Mongo access and a violation of the no-Mongo constraint. Do not use this suite as Phase 3 regression evidence.

## Emergent preview verification

- **PASS** — Preview configuration endpoint reported `database_engine=SQLite`, `database_name=circuit_demo.sqlite3`, and development environment. The API version metadata still reported `2.0.0-phase1`; treat this as stale version metadata, not evidence that every deployed file matches the workspace.
- **PASS** — The preview historical-RCA GET endpoint returned a response for `INV-2026-0142` at `2026-01-15T00:00:00Z`, pinned to the playhead with four hypotheses.
- **PASS** — Browser Replay page rendered seeded compressor timeline, sensor charts, evidence, and the retrospective ranking control. Clicking “Recompute at playhead” displayed four ranked hypotheses, citations, selected timestamp and dataset version, and explicitly stated that the result was not persisted.
- **PASS** — Dashboard and Reports pages had rendered in the prior browser verification; Reports controls were visible.
- **FAIL (non-blocking development diagnostic)** — Browser console reported Vite HMR WebSocket connection closed. No page-level runtime exception was observed; the tested page and API rendered and worked. Do not claim a clean console.
- **NOT TESTED** — Browser-driven report creation/download; deliberately not run against persistent preview storage.
- **NOT TESTED** — Full navigation sweep of every page and real-data upload/investigation flow in the preview.

The browser session used for replay QA was `phase3-f53b52ad6d21`. Browser verification is limited to the pages and interaction listed above.

## Integrity and scope limitations

- No real-world dataset was acquired, loaded, or evaluated.
- JSON is the only implemented report export format; PDF is not implemented.
- Stability perturbations cover the existing ranking weight/penalty and evidence/interval dropping logic; raw sensor perturbation and detector-threshold sweeps are unsupported.
- Browser HMR reported a WebSocket issue even though the Replay page and API worked.
- The legacy integration test attempt made persistent review POSTs as described above; inspect the preview review history before any cleanup. No cleanup or additional live mutation was performed.
- No production-readiness claim is made.

## Remaining actions

1. Review and remove the two deterministic review artifacts from the preview only if they can be unambiguously identified and removal is authorized.
2. Verify the Emergent build/release process updates the API version metadata and serves the intended workspace revision.
3. Perform an authorized, provenance-reviewed real-dataset evaluation using [CIRCUIT_REAL_DATASET_EVALUATION_PLAN.md](./CIRCUIT_REAL_DATASET_EVALUATION_PLAN.md).
4. Run browser-based report export and full-page navigation verification against an isolated preview database.
