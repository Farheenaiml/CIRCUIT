# CIRCUIT v2.0 — PRD

## Original problem statement
Build the foundation (Phase 1 of 8) of CIRCUIT v2.0, a software-only AI-powered root cause investigation platform for industrial machine downtime. Tagline "The Flight Recorder for Machine Downtime". Positioning: "Other tools give you an answer. CIRCUIT gives you an argument you can audit." React+TS (Vite), Tailwind, shadcn/ui, Framer Motion, ECharts, React Flow, TanStack Query, Zustand, Lucide, cmdk; FastAPI + Pydantic v2; persistent DB; file storage. 16 service boundaries, 13 routes, specified colour tokens, Geist/Inter + JetBrains Mono, reusable components, 16 data models, reproducible SYNTHETIC compressor case (fixed seed), honest "Coming in Phase X" placeholders, local run with npm install / npm run dev and uvicorn main:app --reload. (Full text in conversation.)

User choices: local folder file storage; real CSV upload with basic checks; licensed stock photos.

## Architecture
- backend/: main.py (FastAPI), app/core (config, db, errors), app/contracts (Pydantic contracts), app/seed (generator + loader), app/services (one per boundary + planned.py status routers). MongoDB via motor. Local file storage in backend/storage.
- frontend/: Vite + React 19 + TS; lib (typed api client, contract types, queries), store (zustand), components (layout/common/ui/landing), pages.

## Personas
Reliability engineers, plant operations leads, auditors reviewing an RCA.

## Implemented (2026-12-06)
- All 13 routes, AppShell, collapsible sidebar, command palette, 3-panel resizable workspace, evidence drawer, evidence graph, phase placeholders.
- APIs: health, config, modules, seed reload, dashboard summary, assets (+series, maintenance), ingestion (upload/list/detail with quality report), investigations, evidence, anomaly intervals, reports list, planned status endpoints.
- Seed v1.1 (seed 42): 6 assets, 3 cases, 4 hypotheses, 12 evidence items, 5 intervals, 6 maintenance records.
- Testing iteration 1 fixes: removed react-day-picker (npm peer conflict), trip temperature continuity in seed, safer seed reload.

## Phase 2 implemented (2026-12-06)
- Preprocessing with lineage (UTC/Unix epochs, dedup, interpolation, trailing rolling median); dataset versioning; upload rollback.
- Robust Z (median/MAD) + Isolation Forest on chronological pre-trip baseline; shutdown/post-trip separated from faults; runs, intervals and scores persisted per dataset version.
- UI: /datasets/:id page (Signals, Anomaly detection, Data quality, Lineage tabs); workspace Detection tab, seeded/computed interval toggle; charts in UTC.
- Open P1 from test iteration 2: stale run when switching cases, detector-specific affected-sensor cutoff, zero-spread baseline sensors, flags shorter than 3 points, pandas 3 string dtype date detection, concurrent version uploads, synthetic flag on computed intervals.

## Phase 3 implemented (2026-12-06)
- RCA engine (backend/app/analytics/rca.py, services/rca.py, /api/rca/*): TF-IDF retrieval over case evidence + asset maintenance, time-window and asset/case scoping; deterministic ranking final = (0.20T + 0.30S + 0.20M + 0.30R) x (1 - 0.6C); 4 compressor failure-mode rule sets; citations carry source ID, timestamp, dataset version, content hash; /api/rca/records/{id} resolves every cited ID.
- Seeded case ranks Lube viscosity > Bearing > Sensor drift > Inlet filter. Cases without hypotheses -> insufficient (no invented causes). Uploaded runs -> limited-confidence signature findings.
- UI: workspace "Root cause" tab (cards, score breakdown, clickable citations, connections graph, why-this-order summary, SYNTHETIC INPUT / COMPUTED ANALYSIS label); dataset page "Root-cause findings" tab; case switching remounts panels (no stale run/RCA).
- Tests: backend/tests/test_rca_phase3.py (8 pass), backend/tests/rca_api_check.py. Test iteration 3 fixes: dataset-page RCA, run smoothing reused, sensor citations point at the interval containing the peak shift.
- Open from iteration 3: RCA routes unauthenticated (app has no auth), source toggle doesn't switch displayed analysis, temporal top-3 averaging, evidence-panel focus uses seeded links only, no RCA history picker, fresh seed has no run/RCA, summary omits evidence names, EV citations not resolved via API, window includes trip instant, run/version id lookups unindexed, computed intervals not marked synthetic; Phase 2 items (interpolation look-ahead, fixed 3.5 affected-sensor cutoff, 3-sample minimum, low-reading shutdown masking).

## Phase 4 implemented (2026-12-06)
- AI review (services/agents.py, /api/agents/reviews): Investigator + Skeptic on anthropic/claude-sonnet-5-5 via Emergent key; facts-only prompt; statements typed verified/interpretation/uncertainty; citations validated against analysis citations + stored records; unsupported decimals dropped; labelled deterministic fallback; affects_scores=false.
- Counterfactual lab (services/counterfactual.py, /api/counterfactual/*): disable/restore evidence (linked same-source records excluded too; disabled anomaly intervals mute their sensors), weights normalised, penalty weight; real Phase 3 engine; original vs modified deltas; scenarios save/list/load/soft-archive.
- Engine: temporal = sum(top-3)/3; TF-IDF fitted on full corpus with exclusions.
- UI: workspace "AI review" tab; Counterfactual route activated; asset photos in colour (landing stays mono); lazy routes + Vite dep pre-bundling/warmup; 30 s API timeout (reviews 180 s); route error boundary.
- Tests: backend/tests/phase4_api_check.py 26/26 pass; test_rca_phase3.py 8/8.
- Open from test iteration 4: semantic check of LLM claims vs cited text, hash re-verification, auth on new routes, run/version citations not toggleable, scenario reload uses live inputs, Settings/dashboard charts ignore query errors, version switch keeps old run in findings tab, review history picker, archive confirmation/restore, extra indexes, malformed-LLM-JSON fallback, rule-based Skeptic alternatives limited to 0.25 gap.

## Backlog
- P1: case status transitions; error states for secondary queries; case search; anomaly→case links; dataset re-upload as new version; epoch timestamps in CSV; in-app reduce-motion for charts; UTC consistency in charts; Mongo indexes for dataset queries.
- P2 (phases): Phase 2 preprocessing & schema mapping; Phase 3 detection & log extraction; Phase 4 retrieval, evidence mapping, knowledge graph; Phase 5 scoring & agents; Phase 6 counterfactual & stability; Phase 7 replay & ledger; Phase 8 benchmark & reports.

## Next tasks
Phase 2: preprocessing pipeline with transformation logs and dataset versioning.

## Phase 5 implemented (2026-09)
- Evidence Ledger (services/ledger.py, /api/ledger/{case_id}, /verify): append-only application-level SHA-256 hash chain over case evidence; each record seals canonical payload hash + previous record hash. Live verification recomputes from current data → VERIFIED/MISMATCH/UNVERIFIABLE. Idempotent re-seal when evidence set changes. Surfaces source, timestamp, dataset version, provenance, stored+recomputed fingerprints. Honest limitations (no source-authenticity proof, not a notary). SYNTHETIC labels preserved. UI: components/ledger/EvidenceLedger.tsx replaces placeholder.
- Incident Replay (services/replay.py, /api/replay/{case_id}, /at?t=): chronological bundle (sensors downsampled, anomaly intervals, maintenance, event rail, evidence with available_at). Each evidence gated by when it became knowable (sensor_anomaly→observed_end, inspection/maintenance→performed time, spec→always); post-trip findings flagged future_only. /at returns authoritative visibility snapshot (sensor cutoff index, visible/hidden ids). No historical ranking snapshots → RETROSPECTIVE RECOMPUTATION disclaimer. UI: components/replay/IncidentReplay.tsx with scrubber/play, masked sensor traces, NOW+TRIP markers, gated evidence rail.
- Rank Stability (services/stability.py, /api/stability/evaluate): ~300 reproducible perturbations of RCA weights + evidence availability through real score_inputs engine (random.Random(seed*100003+trial)). Reports Top-1/Top-3 frequencies per hypothesis, labelled RANK STABILITY FREQUENCIES (not probabilities of correctness); exposes seed+settings. Deterministic per seed. UI: components/counterfactual/StabilityPanel.tsx inside Counterfactual lab.
- Correctness fixes: DatasetDetail resets/re-picks runId to the current version's runs on version switch (no stale cross-version results); EvidencePool shows linked (same-source) records auto-disabled with LINKED OFF tag + note (CfResult.linked_refs); agents.validate downgrades verified→interpretation when a cited ID is not resolvable to a stored record OR fails ledger fingerprint recheck (_tampered_ids) — never labels unsupported claims VERIFIED; downgraded surfaced in ReviewCard.
- Tests: backend/tests/phase5_api_check.py (30 checks incl. tamper detect/restore, replay time boundaries + future-evidence exclusion + monotonic visibility, deterministic stability, linked-refs). Phase3 pytest 8/8, phase4_api_check 26/26 still pass.
- Out of scope this phase (unchanged placeholders): Fault Injection Lab (benchmark), advanced PDF reporting.
