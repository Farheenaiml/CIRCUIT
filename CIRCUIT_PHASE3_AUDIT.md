# CIRCUIT Phase 3 Audit

**Audit scope:** Existing repository under `/app`; backend services, contracts, SQLite adapter, frontend API/UI contracts, reports, and prior Phase 2 evidence. This audit is the pre-implementation baseline. No production MongoDB connection or write was used.

## Executive assessment

The repository already has working building blocks for counterfactual rescoring, a SHA-256 evidence ledger, time-gated replay, deterministic rank stability, deterministic Investigator/Skeptic reviews, and local hybrid retrieval. These are not uniformly complete: counterfactual inputs silently ignore unknown references and normalize invalid weights; ledger reads can append records under MongoDB and verification does not recompute the ledger record hash; replay loads all series and maintenance for an asset without dataset-version scoping and offers no historical ranking endpoint; stability does not label fragile rankings; and reports are list-only.

The Phase 3 work should retain the existing RCA formula, use only the deterministic agent mode, preserve the current frontend layout, and test using isolated SQLite data. The existing Phase 2 report describes previous live synthetic SQLite/browser tests; those results are prior evidence, not Phase 3 verification. Existing SQLite records and uploaded data must not be reset.

## Feature matrix

| Feature | Audit status | Evidence and gap |
|---|---|---|
| Counterfactual rescoring | **PARTIAL** | `POST /api/counterfactual/evaluate` calls the actual `score_inputs` engine and returns score/rank deltas, linked exclusions, and a baseline comparison. Unknown disabled IDs are silently dropped into `unknown_refs`; weight keys and values are not validated as a complete supported input. No isolated Phase 3 tests existed. |
| Evidence ledger | **PARTIAL** | `backend/app/services/ledger.py` stores canonical payload hashes and chain links. GET and verify call `_seal()` when backend is MongoDB, so reads mutate there. `agents._tampered_ids()` also seals on review creation. `_verify()` does not recompute each `record_hash`, so a forged terminal record hash can pass. `_seal()` suppresses all insert exceptions. SQLite startup seals seeded records; its GET path currently does not append. |
| Incident replay | **PARTIAL** | Bundle/snapshot APIs and UI availability gating exist. The bundle queries sensor series by asset only and maintenance by asset only, without selecting the case dataset/version. The UI filters events/evidence at the playhead, but the backend provides no historical RCA calculation endpoint; stored RCA is retrospective. |
| Rank stability | **PARTIAL** | Deterministic seeded perturbations recalculate scores through the real engine by changing weights/penalty and dropping evidence/intervals. Output disclaims correctness probabilities and reports Top-1/Top-3 frequencies. It does not expose an explicit fragile/robust classification or perturb raw sensor samples/detector thresholds. |
| Investigator/Skeptic | **PARTIAL** | Deterministic fallback and citation validation exist. The request default is `mode="llm"`; Phase 3 checks must explicitly use `mode="deterministic"`. Evidence lookup is stored-record based, but review creation currently invokes ledger sealing as a side effect. No isolated deterministic Investigator/Skeptic tests existed. |
| Hybrid retrieval evaluation | **PARTIAL** | Phase 2 `hybrid_rag.py` records method, ranks, similarities, and latency; it scopes and ranks stored records. The Phase 2 report verifies an actual local model and fallback, but no held-out Recall@k/MRR benchmark or fallback-excluded semantic/hybrid metrics exist. |
| Investigation export | **MISSING** | `/api/reports` only lists `InvestigationReport` records. No generation or download endpoint exists; Reports UI still says generation is not functional. Report contract exists. |
| Fault Injection Lab | **MISSING / OUT OF SCOPE** | `/api/benchmark/status` is only a planned-module status endpoint. The Phase 3 brief does not require adding a lab feature; do not simulate one as implemented. |
| Real industrial dataset readiness | **NOT VERIFIED** | The available compressor dataset and Phase 2 evaluation records are synthetic. No external dataset license, provenance, schema, ground truth, or deployment behavior has been verified. A readiness/evaluation plan is required instead of claiming real-data validation. |
| SQLite safety and relationships | **IMPLEMENTED, prior phase** | Explicit SQLite selection, WAL, transactions, JSON records, relationship enforcement, and local raw-file storage are present. Phase 2 reports isolated SQLite workflow tests; Phase 3 tests must continue to use a separate temporary database. |
| Frontend contracts and design | **IMPLEMENTED, with reporting gap** | API and response types are in `frontend/src/lib/api.ts` and `frontend/src/lib/types.ts`; existing counterfactual, replay, ledger, stability, agent, and Reports components are available. Reports is explicitly marked “Coming in Phase 8”; implementation must update only the directly related report UI and preserve existing styling/layout. |

## Required implementation decisions

1. Make ledger GET/verify read-only on every backend. Add explicit sealing rather than silently appending during a read or review. Verify both evidence payloads and recomputed per-record chain hashes.
2. Reject invalid counterfactual weight inputs and unsupported reference IDs with the repository's structured validation/error behavior; retain the existing scoring formula.
3. Scope replay telemetry and maintenance to the case's dataset/version where linked. Add a historically valid recomputation only if it can be derived from cutoff-filtered stored inputs without claiming to reproduce a ranking originally made at that time.
4. Add an explicit stability fragility indicator based on the observed leader-change fraction; continue to call the real scoring engine and label results as ranking robustness, not cause probabilities.
5. Test Investigator and Skeptic with deterministic mode, verifying citation IDs resolve and that creating reviews does not mutate the ledger.
6. Implement stored JSON report generation/download first. Include investigation, dataset/version, detector/RCA, source-resolved citations and hashes, retrieval method, counterfactual/stability/review records where available, and ledger/citation verification limitations. Do not mark a report verified if source validation fails. Keep generated files under configured storage and persist report metadata.
7. Build a held-out synthetic retrieval evaluation corpus with separate relevance labels. Report Recall@3/@5 and MRR for TF-IDF and semantic/hybrid only when the corresponding method actually executed; count TF-IDF fallback separately and report latency and leakage.
8. Document real-data preparation and evaluation requirements in `CIRCUIT_REAL_DATASET_EVALUATION_PLAN.md`; do not download or use an external dataset until its license/provenance is checked.
9. Run new API and persistence tests against isolated SQLite. Do not run `backend/tests/test_phase5_ledger_replay_stability.py` as written: it directly requires Mongo and modifies evidence records.

## Baseline verification status

- **PASS (prior Phase 2 evidence only)** — `CIRCUIT_EMERGENT_PHASE2_REPORT.md` records 29 targeted tests, an isolated SQLite workflow, prior active-preview synthetic interactions, and local semantic retrieval. These are not Phase 3 test results.
- **NOT TESTED** — Phase 3-specific isolated SQLite regressions, report generation/download, retrieval Recall@k/MRR, historical RCA-at-playhead, and full Phase 3 browser workflow.
- **NOT TESTED** — external industrial dataset use, licensing, or real-world model performance.
- **SAFETY** — preserve current live SQLite data and avoid MongoDB writes and paid LLM requests.
