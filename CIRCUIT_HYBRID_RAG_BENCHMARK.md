# CIRCUIT Hybrid RAG Benchmark

## Result

**PASS — the local Sentence Transformer model executed and produced semantic and hybrid results without fallback.** The evaluation used an isolated temporary SQLite database seeded with synthetic maintenance/inspection records and the same production `rca._docs` asset/version/time filter used by RCA. It made no network calls and invoked no paid API.

Measured at `2026-12-06T22:12:28.883102Z`. Embedding model: `sentence-transformers/all-MiniLM-L6-v2`; Sentence Transformers 5.1.2, Transformers 4.57.6, PyTorch 2.15.0+cpu. Model warmup took 2,841.550 ms. After warmup, all 15 semantic and all 15 hybrid queries used the intended method; **0 fallback queries** were counted as semantic/hybrid success.

## Aggregate metrics

| Method actually used | Evaluated queries | Recall@3 | Recall@5 | MRR | Mean latency/query | p95 latency | Fallbacks excluded |
|---|---:|---:|---:|---:|---:|---:|---:|
| TF-IDF | 15 | 0.9333 | 0.9333 | 0.9000 | 2.562 ms | 6.308 ms | 0 |
| Sentence Transformer semantic | 15 | 1.0000 | 1.0000 | 0.8667 | 161.409 ms | 301.186 ms | 0 |
| TF-IDF + semantic RRF hybrid | 15 | 1.0000 | 1.0000 | 0.9000 | 119.803 ms | 187.594 ms | 0 |

Latency is measured inside the retriever per query after model warmup. It includes the first-query corpus embedding work where applicable, excludes SQLite setup and the one-time 2.842-second model initialization, and is a single run rather than a repeated latency study.

## Categories

| Query category | Queries | TF-IDF Recall@3 / MRR | Semantic Recall@3 / MRR | Hybrid Recall@3 / MRR |
|---|---:|---:|---:|---:|
| Keyword | 3 | 1.0000 / 0.8333 | 1.0000 / 0.8333 | 1.0000 / 0.8333 |
| Semantic paraphrase | 5 | 0.8000 / 0.8000 | 1.0000 / 0.8000 | 1.0000 / 0.9000 |
| Contradictory evidence | 4 | 1.0000 / 1.0000 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |
| Scope filtering | 3 | 1.0000 / 1.0000 | 1.0000 / 0.8333 | 1.0000 / 0.8333 |

The fixture labels are test-only and are not passed into the retrieval functions. Relevant IDs are the low-viscosity sample, the bearing-noise work order, and the contradictory normal-viscosity inspection.

## Integrity and filtering checks

- **PASS** — candidate records were persisted in the isolated SQLite file and loaded through the production RCA filter.
- **PASS** — three eligible records indexed for asset `AST-C201`, dataset version `DS-P2-C201-SYNTH-v1`, cutoff `2026-01-14T12:00:00Z`.
- **PASS** — post-trip teardown `P2-MR-FUTURE-004`, other-asset record `P2-MR-OTHER-ASSET-005`, and other-version record `P2-MR-OTHER-VERSION-006` were excluded before retrieval.
- **PASS** — all three explicit per-query filtering checks passed; no out-of-scope hit was returned by any method.
- **PASS** — zero citation integrity failures: every retrieved reference resolved to a stored record with matching source ID, content hash, and dataset version.

## Limitations

This corpus has only **three eligible records** and 15 synthetic hand-labeled queries. Top-3/top-5 recall is therefore a low bar and does not demonstrate industrial accuracy or generalization. The labels were manually authored for this synthetic fixture, not independently adjudicated. Semantic and hybrid performance has not been evaluated on real industrial records. The result verifies execution and behavior of the current code path—not production readiness.

## Reproduction

From `backend/`, with the model already cached locally:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python -m app.analytics.retrieval_evaluation
```

The evaluator creates an isolated temporary SQLite database each run; it does not read or write the persistent application or preview database.
