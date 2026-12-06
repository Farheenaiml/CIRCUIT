# CIRCUIT Demo Checklist

## Environment safety

- [ ] Use a separate local/demo environment with an isolated temporary SQLite database and storage directory.
- [ ] Confirm `DATABASE_BACKEND=sqlite` and `/api/system/config` reports SQLite.
- [ ] Confirm no MongoDB URL/production credentials are configured for the process.
- [ ] Confirm the backend health endpoint responds before opening the UI.
- [ ] Do not use the persistent Emergent preview for writes.
- [ ] Do not enable paid/external LLM review mode.
- [ ] Clearly label all data and incidents synthetic.

## Demo assets

- [ ] Generate the reproducible CSV from `app.seed.phase2_synthetic.build_csv()`.
- [ ] Confirm frontend/backend versions are from the same checkout.
- [ ] Confirm local CORS and API base URL.
- [ ] Keep source, SQLite file, and generated reports outside Git.

## Workflow

- [ ] Dashboard and synthetic asset list load.
- [ ] Upload CSV and associate it with the synthetic asset.
- [ ] Dataset metadata, quality profile, and version are visible.
- [ ] Invalid CSV rejection is known and can be shown if needed.
- [ ] Run Robust Z-score and Isolation Forest; results come from uploaded data.
- [ ] Show trip cutoff and pre-trip/post-trip separation.
- [ ] Generate deterministic RCA and inspect evidence citations.
- [ ] Run deterministic Investigator/Skeptic and counterfactual.
- [ ] Verify ledger without mutating it during the demo.
- [ ] Show replay and rank stability with their retrospective/sensitivity caveats.
- [ ] Download JSON and PDF report snapshot.
- [ ] Explain synthetic-only and real-data limitations.

## After recording

- [ ] Do not copy the demo DB into source control or a production service.
- [ ] Record any UI/API error and the exact local app version.
- [ ] Do not claim the preview or public deployment passed unless independently tested.

**Current qualification:** The API workflow passed isolated SQLite integration tests; a full local browser write-through has not yet been executed. The existing preview API was unavailable during the last read-only check.
