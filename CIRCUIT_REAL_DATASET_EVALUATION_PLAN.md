# CIRCUIT Real-Dataset Evaluation Plan

## Purpose and readiness

This plan defines the checks required before evaluating CIRCUIT on industrial or otherwise real-world data. Phase 3 validation used only the small synthetic retrieval corpus and seeded compressor case. It does not establish industrial performance or production readiness.

Do not ingest a real dataset until its source, license, privacy constraints, and authorization to process it have been reviewed and recorded.

## 1. Dataset provenance and permission

For each candidate dataset, record:

- Provider, canonical source URL, retrieval date, version, and file checksums.
- License and permitted research/commercial use, redistribution, and derivative-work terms.
- Any confidentiality, personal-data, export-control, or safety restrictions.
- Whether data is synthetic, public, de-identified, or operational.
- Written authorization from the data owner where required.

Reject datasets with unclear ownership or terms. Store provenance with the evaluation artifacts; do not check raw restricted data into Git.

## 2. Data suitability and mapping

Before ingestion, create a reviewed mapping for:

- Asset, unit, machine, and dataset identifiers.
- Timestamp column, timezone, daylight-saving policy, ordering, and expected sampling interval.
- Sensor tag, physical quantity, unit, calibration range, and operating mode.
- Trip/shutdown event time and event type.
- Maintenance and inspection record timestamps, source IDs, and asset relationships.

Keep original source values and units available for audit. Convert units only through explicit, tested mappings. Record assumptions and unmapped fields. Reject ambiguous timestamps or sensor identities rather than guessing.

## 3. Data quality profile

Generate a non-destructive profile before analysis:

- Row counts, time span, duplicate timestamps, duplicate records, and sort order.
- Missing, non-numeric, infinite, and out-of-range values per sensor.
- Sampling gaps, irregular intervals, flatlines, and sensor resets.
- Asset and dataset-version isolation checks.
- Maintenance/inspection source completeness and timestamp validity.
- Trip metadata consistency with the sensor time range.

Define quality thresholds before viewing outcome metrics. Preserve rejected rows and reasons in a separate audit artifact; do not silently impute them. Document any preprocessing and assess whether it could remove precursor signals.

## 4. Ground truth and leakage control

Define the evaluation unit (asset, incident, or trip) and ground-truth labels before running models. Distinguish confirmed cause, suspected cause, symptom, and unknown. Record adjudicator, evidence sources, confidence, and disagreement.

Split data by asset and time, not randomly by row. Keep all records from one incident within one split. Fit preprocessing and any retrieval corpus only on training data. Freeze the held-out test set until parameters and thresholds are finalized. Ensure post-trip inspections, later work orders, and incident conclusions cannot enter pre-trip prediction/evaluation inputs.

## 5. Evaluation protocol and metrics

Run the existing pipeline without changing its scoring formula:

### Detection

- Robust Z-score and Isolation Forest: per-sensor precision, recall, F1, and PR-AUC where event labels permit.
- Event-level detection: event recall, false alarms per asset-day, detection delay, and lead time before trip.
- Report results by sensor, asset, operating regime, missingness stratum, and incident; include confidence intervals and sample counts.

### Evidence retrieval

- Prepare a separate query set with adjudicated relevant evidence IDs and temporal cutoffs.
- Report Recall@k, MRR, and nDCG@k; include per-query results and eligible-query count.
- Measure citation resolution, dataset-version correctness, timestamp cutoff leakage, and source/hash preservation.
- Compare TF-IDF with existing non-LLM alternatives only when all methods use the same held-out queries and candidate corpus.

### RCA

- Evaluate top-1/top-k cause ranking against adjudicated incident labels.
- Report cause coverage, ranking metrics, citation validity, contradiction handling, and temporal-cutoff leakage.
- Have domain reviewers assess explanation traceability and unsupported claims using a blinded rubric.
- Report abstention/insufficient-evidence cases separately; do not treat them as correct classifications.

## 6. Reproducibility and safety

Record code revision, dependency lock state, configuration, dataset checksums, split manifest, random seeds, model versions, and metric scripts. Use an isolated SQLite database and a read-only source-data copy. Do not connect evaluation runs to MongoDB or production services. Do not call paid LLM APIs.

Require review of a sample of false positives, false negatives, missed precursors, and high-confidence incorrect rankings before publishing results. Keep raw records, derived artifacts, and reports under the dataset's access and retention rules.

## 7. Phase 3 baseline; not a real-data result

The Phase 3 synthetic held-out retrieval run had 3 eligible queries:

| Retriever | Recall@3 | Recall@5 | MRR |
|---|---:|---:|---:|
| TF-IDF | 0.6667 | 0.6667 | 0.6667 |
| Semantic | 1.0000 | 1.0000 | 0.8333 |
| Hybrid | 1.0000 | 1.0000 | 0.8333 |

No fallback queries or measured temporal leakage occurred in that run. Three synthetic queries are too few to support generalization or industrial-performance claims.

## 8. Phase 4 synthetic challenge set and real-data decision

The Phase 4 test-only challenge set has 12 manually reviewed paraphrase and contradiction queries against three eligible synthetic maintenance/inspection records. Ground-truth IDs remain in the evaluation fixture and are not passed to the retriever.

| Retriever | Eligible queries | Recall@3 | Recall@5 | MRR | Leakage |
|---|---:|---:|---:|---:|---:|
| TF-IDF | 12 | 0.9167 | 0.9167 | 0.8750 | 0 |
| Semantic | NOT TESTED | — | — | — | — |
| Hybrid | NOT TESTED | — | — | — | — |

Semantic/hybrid successful-retrieval metrics were not collected in this environment: the local sentence-transformer package/model was unavailable, and the isolated tests deliberately block external network access. The API fallback path and hybrid fusion logic are covered by isolated tests, but those tests do not substitute for a real local-model benchmark. The 12-query corpus is small and entirely synthetic.

The official [NASA C-MAPSS catalog entry](https://data.nasa.gov/dataset/c-mapss-aircraft-engine-simulator-data) reported that the simulator/data were unavailable for download, its resource list contained no data, and its metadata marked the dataset non-public. No files were downloaded or evaluated. This dataset therefore cannot currently support a legally verified public evaluation. No other real industrial dataset was accepted because a suitable source and license were not verified.

**Real industrial dataset evaluation: BLOCKED.** Resume only after the data owner/provider makes an accessible resource and its use/redistribution terms explicit, then obtain authorization and follow Sections 1–6 above.
