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

## Backlog
- P1: case status transitions; error states for secondary queries; case search; anomaly→case links; dataset re-upload as new version; epoch timestamps in CSV; in-app reduce-motion for charts; UTC consistency in charts; Mongo indexes for dataset queries.
- P2 (phases): Phase 2 preprocessing & schema mapping; Phase 3 detection & log extraction; Phase 4 retrieval, evidence mapping, knowledge graph; Phase 5 scoring & agents; Phase 6 counterfactual & stability; Phase 7 replay & ledger; Phase 8 benchmark & reports.

## Next tasks
Phase 2: preprocessing pipeline with transformation logs and dataset versioning.
