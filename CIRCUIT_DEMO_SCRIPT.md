# CIRCUIT Demo Script — 6 Minutes

**Purpose:** Demonstrate the verified Phase 4 workflow using only synthetic data in an isolated local SQLite environment. Do not use the persistent Emergent preview for writes. This script describes the demo; the full browser interaction sequence has not yet been executed end-to-end.

## Before recording

- Start the backend and frontend using the isolated local setup in `DEPLOYMENT_GUIDE.md`.
- Confirm `/api/health` succeeds and `/api/system/config` reports SQLite.
- Use a throwaway SQLite database and storage directory, not a user or preview database.
- Generate the reproducible synthetic compressor CSV:

```bash
cd backend
python -c "from app.seed.phase2_synthetic import build_csv; open('/tmp/circuit_phase4_compressor.csv', 'wb').write(build_csv())"
```

- Do not enable external LLM mode. Label every example as synthetic.

## Timed narration

### 0:00–0:35 — Introduction

“CIRCUIT is a flight recorder for machine downtime. It ties sensor behavior to time-bounded maintenance evidence and preserves citations so an engineer can inspect the argument. This is a research/demo build; today’s compressor incident is synthetic, and the rankings are not proof of cause.”

### 0:35–1:15 — Asset and data context

Open the dashboard and asset list. Show the synthetic C-201 asset and explain that telemetry, maintenance notes, and investigation records are fixture data. Call out the active local SQLite demo backend and the isolated storage location.

### 1:15–2:00 — Ingestion and dataset versioning

Open Ingestion and upload `/tmp/circuit_phase4_compressor.csv` associated with the synthetic C-201 asset. Show the accepted dataset, timestamp/profile quality information, and version metadata. Explain that malformed columns/CSV are rejected rather than silently treated as valid sensor data.

### 2:00–2:55 — Real detector results

Run Robust Z-score and Isolation Forest on the uploaded dataset. Show returned intervals/sensor results and the trip boundary. Explain that the scores are calculated from the uploaded synthetic series; post-trip recovery is excluded from pre-trip fault intervals.

### 2:55–4:00 — Evidence retrieval and deterministic RCA

Generate the investigation. Open the ranked hypotheses and inspect supporting/contradicting evidence references, source timestamps, and provenance. Explain that exact retrieval mode is reported and that the small synthetic retrieval metric is not an industrial benchmark.

### 4:00–4:50 — Review and counterfactual

Run deterministic Investigator/Skeptic reviews and show a counterfactual evaluation. State that these are deterministic rules, not independent experts. Compare how removing one cited item affects the ranking; avoid presenting the changed rank as a causal conclusion.

### 4:50–5:40 — Integrity and replay

Open the evidence ledger and verify its chain; show replay at a selected time and rank stability. Emphasize that the ledger verification is read-only and replay is retrospective, not a live forecast.

### 5:40–6:15 — Export and close

Download the JSON snapshot and its PDF rendering. Close with the limitations: synthetic-only detector evidence, small TF-IDF benchmark, semantic/hybrid aggregate metrics not run, no real dataset evaluation, and no production readiness.

## Presenter claims to avoid

- Do not call synthetic output industrially validated, production-ready, or a safety decision.
- Do not describe semantic/hybrid aggregate metrics as passed.
- Do not claim the hosted preview backend is healthy or running SQLite; its health request timed out.
- Do not show credentials, private records, or any production database.
