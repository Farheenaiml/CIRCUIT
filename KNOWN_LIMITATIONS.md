# CIRCUIT Known Limitations

## Verification boundaries

- The existing Emergent preview's `/api/health` endpoint timed out during the latest read-only check. Its backend version, active database mode, API proxy health, and data persistence could not be confirmed.
- Browser verification was read-only. The isolated test suite exercised the workflow through HTTP clients, but a full local browser workflow with data writes has not been run.
- No MongoDB service or production record was accessed. No production MongoDB compatibility test was performed.
- No real industrial dataset was downloaded or evaluated. The official NASA C-MAPSS catalog reported no available resource and non-public status.

## Model and evaluation limits

- The TF-IDF challenge set has 12 entirely synthetic queries and is too small to support industrial performance or generalization claims.
- Semantic and hybrid aggregate retrieval metrics were not run against a locally available embedding model during this verification. External network access is blocked in isolated tests.
- Detector tests use reproducible synthetic failure signals, not labeled industrial telemetry. Thresholds, lead time, false alarms, and reliability under real operating modes are unestablished.
- RCA is deterministic and evidence-backed, but its ranks are not probabilities, causal proof, or a substitute for engineering judgement. Investigator/Skeptic outputs in deterministic mode are rule-based, not independent human or LLM assessments.
- Replay is retrospective; rank stability is a sensitivity summary, not confidence or likelihood.

## Runtime and persistence

- SQLite is a small local/demo adapter. It stores JSON documents in a generic `records` table, with a limited relationship table; queries are filtered in Python. It is not tuned for large datasets, high concurrency, or production-scale analytics.
- Process-restart persistence passed using a temporary local database. Emergent persistent-volume behavior and recovery/backup procedures are not verified.
- Uploaded CSVs are stored in the configured filesystem directory, not inside SQLite. SQLite and file storage must be backed up together for a complete local demo.
- Seed data are synthetic. A seed-version change or explicit reset can replace seed-owned synthetic records.
- SQLite-mode seed, schema and application workflows are tested, but this does not prove MongoDB mode's runtime compatibility in this environment.

## Security and operations

- The application has no authentication/authorization layer and is not suitable for public exposure as-is.
- No formal threat model, security review, penetration test, privacy review, or production dependency audit was completed.
- No deployment, publication, service restart, or persistent-preview reconfiguration was performed.
- External/paid LLM review mode was not used. Do not configure provider credentials for isolated tests.
- The Fault Injection Lab evaluates synthetic data in memory; it is not an industrial validation or live fault-injection capability.

## Product boundary

CIRCUIT is a research/demo application, not a safety instrumented system, machine-control interface, or certified diagnostic product. Do not use its outputs to operate equipment or make safety-critical decisions without independent validation and appropriate engineering controls.
