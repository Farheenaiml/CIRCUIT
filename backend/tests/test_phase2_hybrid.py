"""Phase 2 retrieval and record-scope tests; all persistence is isolated in tmp_path."""
import asyncio
import io
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.analytics import hybrid_rag
from app.analytics import rca
from app.analytics.detectors import detect
from app.analytics.rca import Doc, SensorCtx
from app.contracts.assets import MaintenanceEventIn
from app.contracts.common import Provenance
from app.core.sqlite import SQLiteDatabase
from app.seed.phase2_synthetic import ASSET_ID, CASE_ID, DATASET_ID, build_csv, trip_at
from app.services import assets, rca as rca_service

FIXTURES = Path(__file__).parent / "fixtures"
TRIP = pd.Timestamp("2026-01-14T12:00:00Z")


def _doc(ref_id: str, text: str, source_id: str | None = None) -> Doc:
    return Doc(
        ref_type="maintenance_event",
        ref_id=ref_id,
        text=text,
        at=TRIP - pd.Timedelta(hours=2),
        kind="maintenance_record",
        source_id=source_id or ref_id,
        source_type="maintenance_event",
        content_hash=f"sha256:{ref_id}",
        dataset_version_id="DS-P2-C201-SYNTH-v1",
    )


def _provenance() -> dict:
    return Provenance(
        source="phase2_test",
        generator="pytest",
        generated_at=datetime(2026, 1, 14, 11, tzinfo=timezone.utc),
    ).model_dump(mode="json")


def _maintenance(record: dict) -> dict:
    return {
        **record,
        "technician": record.get("technician", "SYNTHETIC TECHNICIAN"),
        "parts": record.get("parts", []),
        "provenance": _provenance(),
    }


def _evidence(evidence_id: str, source_type: str, source_id: str, observed_start=None) -> dict:
    return {
        "evidence_id": evidence_id,
        "case_id": "INV-P2-C201-SYNTH",
        "kind": "operator_log",
        "title": "Synthetic source record",
        "summary": "Recorded for retrieval scope validation.",
        "source": {"source_type": source_type, "source_id": source_id},
        "observed_start": observed_start,
        "observed_end": observed_start,
        "recorded_at": "2026-01-14T11:00:00+00:00",
        "hypothesis_ids": [],
        "polarity": "neutral",
        "contribution": 0.0,
        "content_hash": f"sha256:{evidence_id}",
        "synthetic": True,
        "provenance": _provenance(),
    }


def test_hybrid_retrieval_fuses_lexical_and_semantic_rankings(monkeypatch):
    docs = [
        _doc("MR-SEMANTIC", "journal bearing film strength is reduced"),
        _doc("MR-LEXICAL", "lubricant oil viscosity below specification"),
        _doc("MR-IRRELEVANT", "routine paint and enclosure inspection"),
    ]
    monkeypatch.setattr(
        hybrid_rag,
        "_semantic_scores",
        lambda *args: np.array([0.95, 0.80, 0.10], dtype=np.float32),
    )
    monkeypatch.setattr(hybrid_rag, "_model_ready", lambda _model: (True, None))

    result = hybrid_rag.retrieve(
        docs, "oil viscosity", "DS-P2-C201-SYNTH-v1", TRIP, limit=3
    )

    assert result.method == "hybrid"
    assert result.methods_used == ["tfidf", "semantic"]
    assert result.items[0]["ref_id"] == "MR-LEXICAL"
    assert result.items[0]["tfidf_rank"] == 1
    assert result.items[0]["semantic_rank"] == 2
    assert result.items[1]["ref_id"] == "MR-SEMANTIC"
    assert result.items[1]["semantic_rank"] == 1


def test_retrieval_deduplicates_a_source_and_reports_tfidf_fallback(monkeypatch):
    docs = [
        _doc("EVIDENCE-1", "journal bearing oil viscosity low", "MR-1"),
        _doc("MR-1", "journal bearing oil viscosity low", "MR-1"),
    ]
    monkeypatch.setattr(
        hybrid_rag,
        "_semantic_scores",
        lambda *args: (_ for _ in ()).throw(RuntimeError("model unavailable")),
    )
    monkeypatch.setattr(hybrid_rag, "_model_ready", lambda _model: (True, None))

    result = hybrid_rag.retrieve(
        docs, "bearing oil viscosity", "DS-P2-C201-SYNTH-v1", TRIP
    )

    assert result.method == "tfidf_fallback"
    assert result.methods_used == ["tfidf"]
    assert result.warning and "TF-IDF fallback used" in result.warning
    assert len(result.items) == 1
    assert result.items[0]["source_id"] == "MR-1"


def test_first_semantic_request_falls_back_while_model_warms(monkeypatch):
    model_name = "test-cold-start-model"
    started = threading.Event()
    release = threading.Event()
    docs = [_doc("MR-1", "lubricant oil viscosity below specification")]

    def warm(_model_name):
        started.set()
        release.wait(timeout=5)
        return object()

    monkeypatch.setattr(hybrid_rag, "_warm_model", warm)
    monkeypatch.setattr(
        hybrid_rag,
        "_semantic_scores",
        lambda *args: np.array([0.8], dtype=np.float32),
    )
    try:
        first = hybrid_rag.retrieve(
            docs, "low oil viscosity", "DS-v1", TRIP, method="hybrid", model_name=model_name
        )
        assert first.method == "tfidf_fallback"
        assert first.warning and "warming" in first.warning
        assert started.wait(timeout=2)

        release.set()
        hybrid_rag._model_warmups[model_name].result(timeout=5)
        second = hybrid_rag.retrieve(
            docs, "low oil viscosity", "DS-v1", TRIP, method="hybrid", model_name=model_name
        )
        assert second.method == "hybrid"
        assert second.warning is None
    finally:
        release.set()
        hybrid_rag._model_warmups.pop(model_name, None)


def test_maintenance_input_requires_timezone_and_preserves_associations():
    data = {
        "performed_at": "2026-01-14T10:00:00+00:00",
        "work_order": "WO-1",
        "event_type": "inspection",
        "description": "Viscosity checked.",
        "technician": "SYNTHETIC TECHNICIAN",
        "case_id": "INV-P2-C201-SYNTH",
        "dataset_version_id": "DS-P2-C201-SYNTH-v1",
        "provenance": _provenance(),
    }

    event = MaintenanceEventIn.model_validate(data)
    assert event.performed_at.utcoffset().total_seconds() == 0
    assert event.case_id == "INV-P2-C201-SYNTH"
    assert event.dataset_version_id == "DS-P2-C201-SYNTH-v1"
    with pytest.raises(ValueError, match="must include a timezone"):
        MaintenanceEventIn.model_validate({**data, "performed_at": "2026-01-14T10:00:00"})


@pytest.mark.parametrize(
    ("detector", "threshold"),
    [("robust_z", None), ("isolation_forest", 0.95)],
)
def test_synthetic_compressor_detects_pre_trip_faults_without_scoring_shutdown(detector, threshold):
    frame = pd.read_csv(io.BytesIO(build_csv()), parse_dates=["timestamp"]).set_index("timestamp")
    frame.index = pd.DatetimeIndex(frame.index).tz_convert("UTC")
    trip = pd.Timestamp(trip_at())

    result = detect(frame, detector, threshold, 0.4, trip)

    assert len(frame) == 433
    faults = [interval for interval in result.intervals if interval.kind == "fault"]
    shutdowns = [interval for interval in result.intervals if interval.kind == "shutdown"]
    assert faults and shutdowns and result.flagged_points > 0
    assert result.trip_idx is not None
    assert all(interval.end_idx < result.trip_idx for interval in faults)
    assert any(interval.start_idx >= result.trip_idx for interval in shutdowns)


def test_deterministic_rca_uses_detected_signals_and_supporting_and_contradictory_records():
    frame = pd.read_csv(io.BytesIO(build_csv()), parse_dates=["timestamp"]).set_index("timestamp")
    frame.index = pd.DatetimeIndex(frame.index).tz_convert("UTC")
    trip = pd.Timestamp(trip_at())
    detection = detect(frame, "robust_z", None, 0.4, trip)
    records = json.loads((FIXTURES / "phase2_records.json").read_text())
    docs = [
        Doc(
            ref_type="maintenance_event",
            ref_id=record["id"],
            text=f"{record['event_type']} {record['work_order']}. {record['description']}",
            at=pd.Timestamp(record["performed_at"]),
            kind="inspection_finding" if record["event_type"] == "inspection" else "maintenance_record",
            source_id=record["id"],
            source_type="maintenance_event",
            content_hash=f"sha256:{record['id']}",
            dataset_version_id=record["dataset_version_id"],
        )
        for record in records[:3]
    ]
    flagged: dict[str, list[str]] = {}
    interval_meta: dict[str, dict] = {}
    fault_intervals = [
        interval for interval in detection.intervals
        if interval.kind == "fault" and interval.end_idx < detection.trip_idx
    ]
    for index, interval in enumerate(fault_intervals):
        interval_id = f"IV-P2-{index}"
        interval_meta[interval_id] = {
            "start": frame.index[interval.start_idx],
            "end": frame.index[interval.end_idx],
            "hash": f"sha256:{interval_id}",
            "dataset_version_id": f"{DATASET_ID}-v1",
        }
        for sensor in interval.affected:
            flagged.setdefault(sensor, []).append(interval_id)
    window = (
        min(item["start"] for item in interval_meta.values()),
        min(max(item["end"] for item in interval_meta.values()), trip),
    )
    ctx = SensorCtx(
        frame=frame,
        baseline=(frame.index[0], frame.index[100]),
        window=window,
        flagged=flagged,
        interval_meta=interval_meta,
        label_basis="detector_flag",
        source={
            "ref_type": "detection_run",
            "ref_id": "RUN-P2-SYNTH",
            "dataset_version_id": f"{DATASET_ID}-v1",
            "hash": "sha256:run",
        },
    )
    hypotheses = [
        {
            "id": f"FM-{mode['code']}",
            "title": f"Signature consistent with {mode['label'].lower()}",
            "component": mode["component"],
            "mechanism": mode["mechanism"],
            "mode": mode,
        }
        for mode in rca.MODES
    ]

    result = rca.rank(hypotheses, docs, ctx, list(frame.columns), trip, library=True)
    lube = next(item for item in result["hypotheses"] if item["hypothesis_id"] == "FM-lube_viscosity")
    truth = json.loads((FIXTURES / "phase2_ground_truth.json").read_text())

    assert set(truth["expected_supporting_record_ids"]) <= set(lube["supporting_evidence_ids"])
    assert set(truth["expected_contradictory_record_ids"]) <= set(lube["contradicting_evidence_ids"])
    assert not set(truth["must_exclude_record_ids"]) & {
        citation["ref_id"] for hypothesis in result["hypotheses"] for citation in hypothesis["citations"]
    }


def test_docs_exclude_future_other_asset_other_version_and_undated_records(
    tmp_path, monkeypatch, allow_loopback_test_client_sockets
):
    records = json.loads((FIXTURES / "phase2_records.json").read_text())
    db = SQLiteDatabase(tmp_path / "phase2.sqlite3")

    async def seed_and_retrieve():
        await db.ensure_schema()
        await db["assets"].insert_one({"id": "AST-C201"})
        await db["assets"].insert_one({"id": "AST-T104"})
        await db["sensor_datasets"].insert_one({"id": DATASET_ID, "asset_id": ASSET_ID})
        await db["sensor_datasets"].insert_one({"id": "DS-P2-T104", "asset_id": "AST-T104"})
        await db["dataset_versions"].insert_one({
            "id": f"{DATASET_ID}-v1", "dataset_id": DATASET_ID, "version": 1,
        })
        await db["dataset_versions"].insert_one({
            "id": f"{DATASET_ID}-v2", "dataset_id": DATASET_ID, "version": 2,
        })
        await db["dataset_versions"].insert_one({
            "id": "DS-P2-T104-v1", "dataset_id": "DS-P2-T104", "version": 1,
        })
        await db["investigation_cases"].insert_one({
            "id": CASE_ID, "asset_id": ASSET_ID, "dataset_id": DATASET_ID,
        })
        await db["investigation_cases"].insert_one({
            "id": "INV-OTHER", "asset_id": ASSET_ID, "dataset_id": DATASET_ID,
        })
        for raw in records:
            await db["maintenance_events"].insert_one(_maintenance(raw))
        await db["evidence_items"].insert_one(_evidence(
            "EV-SENSOR", "sensor_series", DATASET_ID, "2026-01-14T11:00:00+00:00"
        ))
        await db["evidence_items"].insert_one(_evidence(
            "EV-UNDATED", "document", "DOC-UNDATED"
        ))
        await db["evidence_items"].insert_one(_evidence(
            "EV-OTHER-VERSION", "maintenance_event", "P2-MR-OTHER-VERSION-006",
            "2026-01-14T06:00:00+00:00",
        ))
        monkeypatch.setattr(rca_service, "get_db", lambda: db)
        return await rca_service._docs(
            CASE_ID,
            ASSET_ID,
            DATASET_ID,
            f"{DATASET_ID}-v1",
            TRIP,
        )

    docs = asyncio.run(seed_and_retrieve())
    ids = {doc.ref_id for doc in docs}
    ground_truth = json.loads((FIXTURES / "phase2_ground_truth.json").read_text())
    expected_support = set(ground_truth["expected_supporting_record_ids"])
    expected_context = set(ground_truth["expected_context_record_ids"])
    expected_contra = set(ground_truth["expected_contradictory_record_ids"])
    excluded = set(ground_truth["must_exclude_record_ids"])

    assert expected_support | expected_context | expected_contra <= ids
    assert not excluded & ids
    assert not {"EV-UNDATED", "EV-OTHER-VERSION"} & ids
    assert next(doc for doc in docs if doc.ref_id == "EV-SENSOR").dataset_version_id == f"{DATASET_ID}-v1"


def test_maintenance_ingestion_writes_case_and_version_links(
    tmp_path, monkeypatch, allow_loopback_test_client_sockets
):
    db = SQLiteDatabase(tmp_path / "ingestion.sqlite3")

    async def exercise():
        await db.ensure_schema()
        await db["assets"].insert_one({"id": "AST-C201"})
        await db["sensor_datasets"].insert_one({"id": "DS-P2-C201-SYNTH", "asset_id": "AST-C201"})
        await db["dataset_versions"].insert_one({
            "id": "DS-P2-C201-SYNTH-v1", "dataset_id": "DS-P2-C201-SYNTH", "version": 1,
        })
        await db["investigation_cases"].insert_one({
            "id": "INV-P2-C201-SYNTH", "asset_id": "AST-C201", "dataset_id": "DS-P2-C201-SYNTH",
        })
        monkeypatch.setattr(assets, "get_db", lambda: db)
        monkeypatch.setattr(rca_service, "get_db", lambda: db)

        async def asset_exists(_asset_id):
            return object()

        monkeypatch.setattr(assets, "get_asset_or_404", asset_exists)
        monkeypatch.setattr(assets, "transaction", lambda database: database.transaction())
        request = MaintenanceEventIn.model_validate({
            "performed_at": "2026-01-14T10:00:00+00:00",
            "work_order": "WO-INGEST",
            "event_type": "inspection",
            "description": "Synthetic oil sample collected.",
            "technician": "SYNTHETIC TECHNICIAN",
            "case_id": "INV-P2-C201-SYNTH",
            "dataset_version_id": "DS-P2-C201-SYNTH-v1",
            "provenance": _provenance(),
        })
        saved = await assets._store_maintenance("AST-C201", request, inspection=True)
        raw = await db["maintenance_events"].find_one({"id": saved.id})
        assert raw["case_id"] == request.case_id
        assert raw["dataset_version_id"] == request.dataset_version_id
        resolved = await rca_service.resolve_record(saved.id)
        assert resolved.ref_type == "maintenance_event"
        assert resolved.record["id"] == saved.id
        assert resolved.content_hash == rca_service.record_hash(raw)
        connection = db._connect()
        try:
            relations = connection.execute(
                "SELECT parent_collection, parent_key FROM record_relations "
                "WHERE child_collection = 'maintenance_events' AND child_key = ?",
                (saved.id,),
            ).fetchall()
        finally:
            connection.close()
        assert {(row["parent_collection"], row["parent_key"]) for row in relations} == {
            ("assets", "AST-C201"),
            ("dataset_versions", "DS-P2-C201-SYNTH-v1"),
            ("investigation_cases", "INV-P2-C201-SYNTH"),
        }

    asyncio.run(exercise())
