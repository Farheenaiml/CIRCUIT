"""Reproducible, held-out retrieval metrics for the synthetic Phase 2 corpus."""
import asyncio
import json
import statistics
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Any

import pandas as pd

from app.analytics import hybrid_rag, rca
from app.core.sqlite import SQLiteDatabase
from app.services import rca as rca_service
from app.analytics.rca import Doc

FIXTURES = Path(__file__).resolve().parents[2] / "tests" / "fixtures"
GROUND_TRUTH = FIXTURES / "phase2_ground_truth.json"
RECORDS = FIXTURES / "phase2_records.json"
QUERIES = FIXTURES / "phase3_retrieval_queries.json"


def load_held_out_corpus() -> tuple[list[rca.Doc], list[dict], set[str]]:
    truth = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    queries = json.loads(QUERIES.read_text(encoding="utf-8"))
    cutoff = pd.Timestamp(truth["trip_at"])
    expected_version = f"{truth['dataset_id']}-v1"
    excluded = set(truth["must_exclude_record_ids"])
    records = json.loads(RECORDS.read_text(encoding="utf-8"))
    generated_at = "2026-01-14T11:00:00+00:00"

    async def create_corpus(db: SQLiteDatabase) -> list[rca.Doc]:
        await db.ensure_schema()
        for asset_id in {record["asset_id"] for record in records}:
            await db["assets"].insert_one({"id": asset_id})
        await db["sensor_datasets"].insert_many([
            {"id": truth["dataset_id"], "asset_id": truth["asset_id"]},
            {"id": "DS-P2-T104", "asset_id": "AST-T104"},
        ])
        await db["dataset_versions"].insert_many([
            {"id": f"{truth['dataset_id']}-v1", "dataset_id": truth["dataset_id"], "version": 1},
            {"id": f"{truth['dataset_id']}-v2", "dataset_id": truth["dataset_id"], "version": 2},
            {"id": "DS-P2-T104-v1", "dataset_id": "DS-P2-T104", "version": 1},
        ])
        await db["investigation_cases"].insert_one({
            "id": truth["case_id"], "asset_id": truth["asset_id"], "dataset_id": truth["dataset_id"],
        })
        for record in records:
            await db["maintenance_events"].insert_one({
                **record,
                "technician": record.get("technician") or "SYNTHETIC TECHNICIAN",
                "parts": record.get("parts") or [],
                "provenance": {
                    "source": "synthetic_retrieval_fixture",
                    "generator": "retrieval_evaluation",
                    "generated_at": generated_at,
                    "notes": "Synthetic benchmark fixture",
                },
            })
        return await rca_service._docs(
            truth["case_id"], truth["asset_id"], truth["dataset_id"], expected_version, cutoff, db=db,
        )

    with tempfile.TemporaryDirectory(prefix="circuit-rag-eval-") as directory:
        db = SQLiteDatabase(Path(directory) / "benchmark.sqlite3")
        docs = asyncio.run(create_corpus(db))
    return docs, queries, excluded


def _warm_model_for_benchmark() -> tuple[bool, str | None, float]:
    started = perf_counter()
    ready, warning = hybrid_rag._model_ready(hybrid_rag.MODEL_NAME)
    if not ready:
        with hybrid_rag._cache_lock:
            future = hybrid_rag._model_warmups[hybrid_rag.MODEL_NAME]
        try:
            future.result()
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}", (perf_counter() - started) * 1000
    ready, warning = hybrid_rag._model_ready(hybrid_rag.MODEL_NAME)
    return ready, warning, (perf_counter() - started) * 1000


def evaluate_retrieval(
    methods: tuple[str, ...] = ("tfidf", "semantic", "hybrid"),
    limit: int = 5,
    warm_semantic_model: bool = False,
) -> dict:
    docs, queries, excluded = load_held_out_corpus()
    truth = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    expected_version = f"{truth['dataset_id']}-v1"
    if not docs:
        raise RuntimeError("The isolated SQLite retrieval corpus contains no eligible records.")
    if set(doc.ref_id for doc in docs) & excluded:
        raise RuntimeError("The isolated SQLite corpus contains records marked out of scope.")
    unknown_relevant = {
        ref_id for query in queries for ref_id in query["relevant_ids"]
        if ref_id not in {doc.ref_id for doc in docs}
    }
    if unknown_relevant:
        raise RuntimeError(f"Ground-truth references are not present in the eligible corpus: {sorted(unknown_relevant)}")
    eligible_ids = {doc.ref_id for doc in docs}
    filter_test_results = [
        {
            "query_id": query["query_id"],
            "excluded_ids": query["must_exclude_ids"],
            "indexed_excluded_ids": sorted(set(query["must_exclude_ids"]) & eligible_ids),
            "passed": not (set(query["must_exclude_ids"]) & eligible_ids),
        }
        for query in queries if query.get("must_exclude_ids")
    ]

    semantic_model: dict[str, Any] = {"requested": warm_semantic_model, "loaded": False, "warmup_ms": None, "error": None}
    if warm_semantic_model and any(method in ("semantic", "hybrid") for method in methods):
        loaded, warning, warmup_ms = _warm_model_for_benchmark()
        semantic_model.update({"loaded": loaded, "warmup_ms": round(warmup_ms, 3), "error": None if loaded else warning})

    methods_used: dict[str, Any] = {}
    integrity_failures: list[dict[str, str]] = []
    doc_by_id = {doc.ref_id: doc for doc in docs}
    for method in methods:
        valid_rows = []
        latencies = []
        fallback_latencies = []
        fallback_count = 0
        leakage_count = 0
        for query in queries:
            result = hybrid_rag.retrieve(
                docs,
                query["query"],
                docs[0].dataset_version_id if docs else None,
                pd.Timestamp("2026-01-14T12:00:00Z"),
                limit=limit,
                method=method,
            )
            returned_ids = [item["ref_id"] for item in result.items]
            leakage_count += len(set(returned_ids) & excluded)
            for item in result.items:
                doc = doc_by_id.get(item["ref_id"])
                if (
                    doc is None or item.get("content_hash") != doc.content_hash
                    or item.get("source_id") != doc.source_id
                    or item.get("dataset_version_id") != expected_version
                ):
                    integrity_failures.append({
                        "method": method,
                        "query_id": query["query_id"],
                        "ref_id": item["ref_id"],
                    })
            if result.method != method:
                fallback_count += 1
                fallback_latencies.append(result.latency_ms)
                continue
            latencies.append(result.latency_ms)
            relevant = set(query["relevant_ids"])
            ranks = [rank for rank, ref_id in enumerate(returned_ids, start=1) if ref_id in relevant]
            valid_rows.append({
                "category": query["category"],
                "recall_at_3": len(relevant & set(returned_ids[:3])) / len(relevant),
                "recall_at_5": len(relevant & set(returned_ids[:5])) / len(relevant),
                "reciprocal_rank": 1 / ranks[0] if ranks else 0.0,
            })
        metrics = {}
        categories = {}
        if valid_rows:
            metrics = {
                key: round(statistics.mean(row[key] for row in valid_rows), 4)
                for key in ("recall_at_3", "recall_at_5", "reciprocal_rank")
            }
            for category in sorted({row["category"] for row in valid_rows}):
                category_rows = [row for row in valid_rows if row["category"] == category]
                categories[category] = {
                    "queries": len(category_rows),
                    "recall_at_3": round(statistics.mean(row["recall_at_3"] for row in category_rows), 4),
                    "recall_at_5": round(statistics.mean(row["recall_at_5"] for row in category_rows), 4),
                    "mrr": round(statistics.mean(row["reciprocal_rank"] for row in category_rows), 4),
                }
        methods_used[method] = {
            "metrics": metrics,
            "metrics_by_category": categories,
            "evaluated_queries": len(valid_rows),
            "fallback_queries_excluded": fallback_count,
            "latency_ms_mean": round(statistics.mean(latencies), 3) if latencies else None,
            "latency_ms_p95": round(float(pd.Series(latencies).quantile(0.95)), 3) if latencies else None,
            "latency_ms_max": round(max(latencies), 3) if latencies else None,
            "fallback_latency_ms_mean": round(statistics.mean(fallback_latencies), 3) if fallback_latencies else None,
            "leakage_count": leakage_count,
        }
    return {
        "corpus": "records persisted to isolated temporary SQLite and loaded through the production RCA scope filter",
        "query_set": "15 manually reviewed synthetic keyword, semantic-paraphrase, contradiction, and scope-filter queries; labels are test-only and are not passed to retrieval",
        "synthetic": True,
        "query_count": len(queries),
        "indexed_documents": len(docs),
        "candidate_ids": [doc.ref_id for doc in docs],
        "excluded_ids": sorted(excluded),
        "scope_filter_checks": {
            "asset_id": truth["asset_id"],
            "dataset_version_id": expected_version,
            "reference_time": truth["trip_at"],
            "out_of_scope_records_in_index": sorted(set(doc.ref_id for doc in docs) & excluded),
            "future_evidence_excluded": "P2-MR-FUTURE-004" not in {doc.ref_id for doc in docs},
            "other_asset_excluded": "P2-MR-OTHER-ASSET-005" not in {doc.ref_id for doc in docs},
            "other_version_excluded": "P2-MR-OTHER-VERSION-006" not in {doc.ref_id for doc in docs},
        },
        "query_filter_checks": filter_test_results,
        "citation_integrity_failures": integrity_failures,
        "semantic_model": semantic_model,
        "methods": methods_used,
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "note": "Synthetic-only benchmark. Semantic and hybrid fallback responses are excluded from success metrics; fallback counts and latency are reported separately. Latency includes retriever work per query after model warmup and excludes SQLite corpus setup.",
    }


if __name__ == "__main__":
    print(json.dumps(evaluate_retrieval(warm_semantic_model=True), indent=2, sort_keys=True))
