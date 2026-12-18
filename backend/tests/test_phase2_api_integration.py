"""HTTP-level Phase 2 workflow on an isolated SQLite database; never touches MongoDB."""
import asyncio
import importlib.util
import sys
import types
from dataclasses import replace
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.contracts.common import Provenance
from app.contracts.evidence import EvidenceItem
from app.contracts.investigation import Hypothesis, InvestigationCase
from app.analytics import hybrid_rag
from app.core import config as config_module
from app.core import db as db_module
from app.core import workspace as workspace_module
from app.core.db import Col
from app.core.errors import register_error_handlers
from app.seed.loader import load_seed
from app.seed.phase2_synthetic import ASSET_ID, CASE_ID, DATASET_ID, build_csv, trip_at
from app.services import anomaly, ingestion, rca, replay, reporting, system

if "emergentintegrations.llm.chat" not in sys.modules and importlib.util.find_spec("emergentintegrations") is None:
    llm_package = types.ModuleType("emergentintegrations")
    llm_module = types.ModuleType("emergentintegrations.llm")
    chat_module = types.ModuleType("emergentintegrations.llm.chat")

    class DisabledLlmChat:
        def __init__(self, *_args, **_kwargs):
            raise RuntimeError("LLM calls are disabled in isolated tests.")

    chat_module.LlmChat = DisabledLlmChat
    chat_module.UserMessage = type("UserMessage", (), {})
    sys.modules.update({
        "emergentintegrations": llm_package,
        "emergentintegrations.llm": llm_module,
        "emergentintegrations.llm.chat": chat_module,
    })

from main import api


def _provenance() -> dict:
    return Provenance(
        source="phase2_integration_test",
        generator="pytest",
        generated_at=datetime(2026, 1, 14, 11, tzinfo=timezone.utc),
    ).model_dump(mode="json")


def test_complete_synthetic_investigation_http_workflow_uses_isolated_sqlite(
    tmp_path, monkeypatch, allow_loopback_test_client_sockets
):
    settings = replace(
        config_module.settings,
        database_backend="sqlite",
        mongo_url=None,
        db_name="",
        sqlite_database_path=tmp_path / "circuit.sqlite3",
        storage_dir=tmp_path / "storage",
    )
    for module in (db_module, workspace_module, ingestion, anomaly, rca, replay, reporting, system):
        monkeypatch.setattr(module, "settings", settings)
    monkeypatch.setattr(hybrid_rag, "_model_ready", lambda _model: (False, "isolated test fallback"))
    db_module.close_db()
    database = db_module.get_db()
    asyncio.run(database.ensure_schema())
    asyncio.run(load_seed())

    application = FastAPI()
    application.include_router(api)
    register_error_handlers(application)
    synthetic_csv = build_csv()
    trip = trip_at()
    dataset_id = DATASET_ID
    case = InvestigationCase(
        id=CASE_ID,
        title="Synthetic C-201 low lubricant viscosity event",
        asset_id=ASSET_ID,
        status="open",
        severity="high",
        opened_at=datetime(2026, 1, 14, 11, tzinfo=timezone.utc),
        downtime_start=trip,
        summary="Synthetic compressor trip for Phase 2 verification.",
        owner="Synthetic QA",
        dataset_id=dataset_id,
        synthetic=True,
        provenance=_provenance(),
    )
    hypothesis = Hypothesis(
        id="H-P2-LUBE",
        case_id=CASE_ID,
        title="Lubricant viscosity below specification",
        component="Lubrication system",
        mechanism="Thin lubricant reduces bearing film pressure.",
        prior_score=0.5,
        synthetic=True,
    )

    with TestClient(application) as client:
        health = client.get("/api/health")
        runtime = client.get("/api/system/config")
        assert health.status_code == 200 and health.json()["database"] == "ok"
        assert runtime.status_code == 200 and runtime.json()["database_engine"] == "SQLite"

        uploaded = client.post(
            "/api/ingestion/datasets",
            files={"file": ("phase2_c201_synthetic.csv", synthetic_csv, "text/csv")},
            data={"name": "PHASE2 synthetic C-201", "asset_id": ASSET_ID},
        )
        assert uploaded.status_code == 201, uploaded.text
        dataset = uploaded.json()["dataset"]
        dataset_id = dataset["id"]
        assert "synthetic C-201" in dataset["name"]
        assert uploaded.json()["versions"][0]["row_count"] == 433
        assert client.get(f"/api/ingestion/datasets/{dataset_id}").status_code == 200

        database = db_module.get_db()
        asyncio.run(database["investigation_cases"].insert_one(
            case.model_copy(update={"dataset_id": dataset_id}).to_mongo()
        ))
        asyncio.run(database["hypotheses"].insert_one(hypothesis.to_mongo()))

        new_version = client.post(
            "/api/ingestion/datasets",
            files={"file": ("phase2_c201_synthetic_v2.csv", synthetic_csv, "text/csv")},
            data={"name": "PHASE2 synthetic C-201 v2", "dataset_id": dataset_id},
        )
        assert new_version.status_code == 201, new_version.text
        assert len(new_version.json()["versions"]) == 2
        assert new_version.json()["dataset"]["current_version"] == 2

        def add_record(endpoint: str, record_id: str, event_type: str, description: str, timestamp: str):
            return client.post(
                f"/api/assets/{ASSET_ID}/{endpoint}",
                json={
                    "id": record_id,
                    "performed_at": timestamp,
                    "work_order": f"WO-{record_id}",
                    "event_type": event_type,
                    "description": description,
                    "technician": "SYNTHETIC TECHNICIAN",
                    "case_id": CASE_ID,
                    "dataset_version_id": f"{dataset_id}-v1",
                    "synthetic": True,
                    "provenance": _provenance(),
                },
            )

        supporting = add_record(
            "maintenance",
            "P2-API-SUPPORT",
            "lubrication",
            "A substitute lubricant batch was installed; laboratory viscosity is below specification.",
            "2026-01-14T08:00:00+00:00",
        )
        contradictory = add_record(
            "inspections",
            "P2-API-CONTRA",
            "inspection",
            "Oil analysis confirms viscosity within specification and no lubricant degradation.",
            "2026-01-14T10:00:00+00:00",
        )
        future = add_record(
            "inspections",
            "P2-API-FUTURE",
            "inspection",
            "Post-trip teardown notes dark lubricant and localized journal-pad scoring.",
            "2026-01-14T12:30:00+00:00",
        )
        assert supporting.status_code == 201, supporting.text
        assert contradictory.status_code == 201, contradictory.text
        assert future.status_code == 201, future.text

        run_response = client.post(
            "/api/anomaly/runs",
            json={"dataset_id": dataset_id, "version": 1, "detector": "robust_z", "case_id": CASE_ID},
        )
        assert run_response.status_code == 201, run_response.text
        run = run_response.json()["run"]
        assert run["trip_source"] == "case"
        assert run["execution_metrics"]["preprocessing_ms"] >= 0
        assert run["execution_metrics"]["detection_ms"] > 0
        assert run["execution_metrics"]["total_ms"] >= run["execution_metrics"]["detection_ms"]
        assert run["fault_interval_count"] > 0
        assert run["shutdown_interval_count"] > 0
        assert all(
            interval["phase"] != "post_trip"
            for interval in run_response.json()["intervals"]
            if interval["label"] == "abnormal"
        )

        analysis_response = client.post(
            "/api/rca/analyses",
            json={"case_id": CASE_ID, "run_id": run["id"]},
        )
        assert analysis_response.status_code == 201, analysis_response.text
        analysis = analysis_response.json()
        assert analysis["dataset_version_id"] == f"{dataset_id}-v1"
        assert analysis["execution_metrics"]["anomaly_detection_ms"] == run["execution_metrics"]["detection_ms"]
        assert analysis["execution_metrics"]["retrieval_ms"] >= 0
        assert analysis["execution_metrics"]["rca_processing_ms"] > 0
        assert analysis["execution_metrics"]["total_ms"] >= analysis["execution_metrics"]["rca_processing_ms"]
        assert analysis["execution_metrics"]["total_includes_persistence"] is False
        assert analysis["retrieval_mode"] == "tfidf_fallback"
        assert analysis["retrieval_metrics"]["methods_used"] == ["tfidf_fallback"]
        ranked = analysis["hypotheses"]
        assert ranked and ranked[0]["hypothesis_id"] == "H-P2-LUBE"
        cited_ids = {
            citation["ref_id"]
            for hypothesis_item in ranked
            for citation in hypothesis_item["citations"]
        }
        assert {"P2-API-SUPPORT", "P2-API-CONTRA"} <= cited_ids
        assert "P2-API-FUTURE" not in cited_ids

        retrieval = client.get(
            "/api/rca/retrieve",
            params={"case_id": CASE_ID, "q": "substitute lubricant low viscosity", "method": "tfidf"},
        )
        assert retrieval.status_code == 200, retrieval.text
        assert retrieval.json()["items"]
        assert all(item["dataset_version_id"] in (None, f"{dataset_id}-v1") for item in retrieval.json()["items"])

        resolved = client.get("/api/rca/records/P2-API-SUPPORT")
        assert resolved.status_code == 200
        assert resolved.json()["ref_type"] == "maintenance_event"
        assert resolved.json()["content_hash"]
        history = client.get("/api/investigations")
        assert history.status_code == 200
        assert CASE_ID in {item["id"] for item in history.json()["items"]}

        for role in ("investigator", "skeptic"):
            review = client.post("/api/agents/reviews", json={
                "analysis_id": analysis["id"], "role": role, "mode": "deterministic",
            })
            assert review.status_code == 201, review.text
            assert review.json()["generator"] == "deterministic_fallback"
            assert review.json()["validation"]["citations_valid"] > 0

        counterfactual = client.post("/api/counterfactual/evaluate", json={
            "analysis_id": analysis["id"], "disabled_refs": ["P2-API-SUPPORT"],
        })
        assert counterfactual.status_code == 200, counterfactual.text
        assert counterfactual.json()["original_matches_stored"] is True
        assert counterfactual.json()["modified"]
        saved_scenario = client.post("/api/counterfactual/scenarios", json={
            "analysis_id": analysis["id"], "disabled_refs": ["P2-API-SUPPORT"], "name": "Disable synthetic oil sample",
        })
        assert saved_scenario.status_code == 201, saved_scenario.text
        assert client.get(f"/api/counterfactual/scenarios?case_id={CASE_ID}").json()["total"] == 1

        support_record = asyncio.run(database[Col.MAINTENANCE].find_one({"id": "P2-API-SUPPORT"}))
        ledger_evidence = EvidenceItem(
            evidence_id="EV-P4-SYNTH-001",
            case_id=CASE_ID,
            kind="maintenance_record",
            title="Synthetic low-viscosity sample",
            summary="Synthetic maintenance source linked to the uploaded compressor dataset.",
            source={
                "source_type": "maintenance_event",
                "source_id": "P2-API-SUPPORT",
                "excerpt": support_record["description"],
            },
            observed_start=support_record["performed_at"],
            observed_end=support_record["performed_at"],
            recorded_at=datetime(2026, 1, 14, 11, tzinfo=timezone.utc),
            hypothesis_ids=["H-P2-LUBE"],
            polarity="supports",
            contribution=0.8,
            contribution_basis="computed",
            content_hash=rca.record_hash(support_record),
            synthetic=True,
            provenance=Provenance(
                source="synthetic_phase4_test",
                generator="pytest",
                generated_at=datetime(2026, 1, 14, 11, tzinfo=timezone.utc),
            ),
        )
        asyncio.run(database[Col.EVIDENCE].insert_one(ledger_evidence.to_mongo()))
        sealed = client.post(f"/api/ledger/{CASE_ID}/seal")
        assert sealed.status_code == 200, sealed.text
        assert sealed.json()["chain_state"] == "VERIFIED"
        assert sealed.json()["unsealed_evidence_ids"] == []
        assert client.get(f"/api/ledger/{CASE_ID}/verify").json()["chain_state"] == "VERIFIED"

        replay_bundle = client.get(f"/api/replay/{CASE_ID}")
        assert replay_bundle.status_code == 200, replay_bundle.text
        assert replay_bundle.json()["dataset_version_id"] == f"{dataset_id}-v1"
        replay_rca = client.get(
            f"/api/replay/{CASE_ID}/rca",
            params={"t": trip.isoformat(), "analysis_id": analysis["id"]},
        )
        assert replay_rca.status_code == 200, replay_rca.text
        assert replay_rca.json()["reference_basis"] == "replay_playhead"
        assert replay_rca.json()["retrieval_mode"] == "tfidf_fallback"

        stability_result = client.post("/api/stability/evaluate", json={
            "analysis_id": analysis["id"], "trials": 20, "seed": 2026,
        })
        assert stability_result.status_code == 200, stability_result.text
        assert stability_result.json()["trials"] == 20
        assert "NOT probabilities" in stability_result.json()["label"]

        generated_report = client.post("/api/reports", json={"case_id": CASE_ID})
        assert generated_report.status_code == 201, generated_report.text
        assert generated_report.json()["verification_status"] == "verified"
        json_export = client.get(f"/api/reports/{generated_report.json()['id']}/download")
        assert json_export.status_code == 200 and json_export.json()["root_cause_analysis"]["id"] == analysis["id"]
        pdf_export = client.get(f"/api/reports/{generated_report.json()['id']}/download?format=pdf")
        assert pdf_export.status_code == 200 and pdf_export.content.startswith(b"%PDF-")

        invalid = client.post(
            "/api/ingestion/datasets",
            files={"file": ("invalid.csv", b"alpha,beta\n1,2\n", "text/csv")},
            data={"name": "invalid csv"},
        )
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "no_timestamp_column"

    db_module.close_db()
    reopened = db_module.get_db()
    persisted = asyncio.run(reopened["sensor_datasets"].find_one({"id": dataset_id}))
    persisted_case = asyncio.run(reopened["investigation_cases"].find_one({"id": CASE_ID}))
    persisted_analysis = asyncio.run(reopened["rca_analyses"].find_one({"id": analysis["id"]}))
    persisted_review_count = asyncio.run(reopened[Col.REVIEWS].count_documents({"analysis_id": analysis["id"]}))
    persisted_scenario_count = asyncio.run(reopened[Col.SCENARIOS].count_documents({"case_id": CASE_ID}))
    persisted_report = asyncio.run(reopened[Col.REPORTS].find_one({"case_id": CASE_ID}))
    persisted_ledger = asyncio.run(reopened[Col.LEDGER].count_documents({"case_id": CASE_ID}))
    assert persisted["current_version"] == 2
    assert persisted_case["dataset_id"] == dataset_id
    assert persisted_analysis["dataset_version_id"] == f"{dataset_id}-v1"
    assert persisted_review_count == 2
    assert persisted_scenario_count == 1
    assert persisted_report["format"] == "json"
    assert persisted_ledger == 1
    db_module.close_db()
