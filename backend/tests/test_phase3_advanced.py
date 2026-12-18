"""Phase 3 advanced flows against an isolated SQLite database."""
import asyncio
import copy
import importlib.util
import json
import sys
import types
from dataclasses import replace

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.analytics import hybrid_rag
from app.core import config as config_module
from app.core import db as db_module
from app.core import workspace as workspace_module
from app.core.db import Col
from app.core.errors import register_error_handlers
from app.seed import compressor_case
from app.seed.loader import load_seed
from app.services import agents, anomaly, ingestion, rca as rca_service, system
from app.services import ledger
from app.services import replay as replay_service
from app.services import reporting
from app.services.groq import GroqError
from app.seed.phase2_synthetic import ASSET_ID, build_csv, trip_at

if "emergentintegrations.llm.chat" not in sys.modules and importlib.util.find_spec("emergentintegrations") is None:
    llm_package = types.ModuleType("emergentintegrations")
    llm_module = types.ModuleType("emergentintegrations.llm")
    chat_module = types.ModuleType("emergentintegrations.llm.chat")
    chat_module.LlmChat = type("LlmChat", (), {})
    chat_module.UserMessage = type("UserMessage", (), {})
    sys.modules.update({
        "emergentintegrations": llm_package,
        "emergentintegrations.llm": llm_module,
        "emergentintegrations.llm.chat": chat_module,
    })

from main import api

CASE_ID = compressor_case.CASE_ID


@pytest.fixture
def phase3_client(tmp_path, monkeypatch, allow_loopback_test_client_sockets):
    settings = replace(
        config_module.settings,
        database_backend="sqlite",
        mongo_url=None,
        db_name="",
        sqlite_database_path=tmp_path / "phase3.sqlite3",
        storage_dir=tmp_path / "storage",
    )
    db_module.close_db()
    monkeypatch.setattr(db_module, "settings", settings)
    monkeypatch.setattr(workspace_module, "settings", settings)
    monkeypatch.setattr(ingestion, "settings", settings)
    monkeypatch.setattr(anomaly, "settings", settings)
    monkeypatch.setattr(rca_service, "settings", settings)
    monkeypatch.setattr(system, "settings", settings)
    monkeypatch.setattr(replay_service, "settings", settings)
    monkeypatch.setattr(reporting, "settings", settings)
    monkeypatch.setattr(hybrid_rag, "_model_ready", lambda _model: (False, "test fallback"))
    database = db_module.get_db()
    asyncio.run(database.ensure_schema())
    asyncio.run(load_seed())
    asyncio.run(ledger.initialize_seeded_ledger())

    application = FastAPI()
    application.include_router(api)
    register_error_handlers(application)
    with TestClient(application) as client:
        yield client, database, settings
    db_module.close_db()


def _create_seeded_analysis(client: TestClient) -> dict:
    response = client.post("/api/rca/analyses", json={"case_id": CASE_ID, "use_seeded_labels": True})
    assert response.status_code == 201, response.text
    return response.json()


def test_uploaded_dataset_creates_real_case_detection_rca_and_review(phase3_client):
    client, _, _ = phase3_client
    upload = client.post(
        "/api/ingestion/datasets",
        files={"file": ("uploaded_case.csv", build_csv(), "text/csv")},
        data={"name": "Uploaded compressor telemetry", "asset_id": ASSET_ID},
    )
    assert upload.status_code == 201, upload.text
    dataset_id = upload.json()["dataset"]["id"]
    assert upload.json()["dataset"]["origin"] == "uploaded"

    created = client.post("/api/investigations", json={
        "dataset_id": dataset_id,
        "title": "C-201 uploaded-data investigation",
        "summary": "Investigate the uploaded sensor export.",
        "severity": "high",
        "downtime_start": trip_at().isoformat(),
        "candidate_causes": ["Bearing wear", "Lubricant degradation"],
    })
    assert created.status_code == 201, created.text
    case = created.json()["case"]
    assert case["synthetic"] is False
    assert case["dataset_id"] == dataset_id
    assert len(created.json()["hypotheses"]) == 2
    assert {hyp["score_basis"] for hyp in created.json()["hypotheses"]} == {"user_supplied"}

    run_response = client.post("/api/anomaly/runs", json={
        "dataset_id": dataset_id,
        "detector": "robust_z",
        "case_id": case["id"],
    })
    assert run_response.status_code == 201, run_response.text
    run = run_response.json()["run"]
    assert run["case_id"] == case["id"]
    assert run["input_origin"] == "uploaded"

    analysis_response = client.post("/api/rca/analyses", json={
        "case_id": case["id"],
        "run_id": run["id"],
    })
    assert analysis_response.status_code == 201, analysis_response.text
    analysis = analysis_response.json()
    assert analysis["input_origin"] == "uploaded"
    assert {item["title"] for item in analysis["hypotheses"]} == {"Bearing wear", "Lubricant degradation"}

    review_response = client.post("/api/agents/reviews", json={
        "analysis_id": analysis["id"],
        "role": "investigator",
        "mode": "deterministic",
    })
    assert review_response.status_code == 201, review_response.text
    assert review_response.json()["case_id"] == case["id"]


def test_llm_review_falls_back_when_groq_returns_an_error(phase3_client, monkeypatch):
    client, _, _ = phase3_client
    analysis = _create_seeded_analysis(client)

    async def fail_completion(*_args, **_kwargs):
        raise GroqError(502, "Groq could not find the configured model. Check GROQ_MODEL and confirm model access.")

    monkeypatch.setattr(agents, "complete", fail_completion)
    response = client.post("/api/agents/reviews", json={
        "analysis_id": analysis["id"],
        "role": "investigator",
        "mode": "llm",
    })

    assert response.status_code == 201, response.text
    assert response.json()["generator"] == "deterministic_fallback"
    assert response.json()["fallback_reason"] == "Groq could not find the configured model. Check GROQ_MODEL and confirm model access."


def test_investigation_creation_rejects_seeded_and_unlinked_datasets(phase3_client):
    client, _, _ = phase3_client
    seeded = client.post("/api/investigations", json={
        "dataset_id": "DS-C201-SEED",
        "title": "A seeded dataset should not be accepted",
        "candidate_causes": ["Bearing wear"],
    })
    assert seeded.status_code == 422
    assert seeded.json()["error"]["code"] == "dataset_not_uploaded"

    upload = client.post(
        "/api/ingestion/datasets",
        files={"file": ("unlinked.csv", b"timestamp,value\n2026-01-01T00:00:00Z,1\n", "text/csv")},
        data={"name": "Unlinked telemetry"},
    )
    assert upload.status_code == 201, upload.text
    missing_causes = client.post("/api/investigations", json={
        "dataset_id": upload.json()["dataset"]["id"],
        "title": "A candidate cause is required",
    })
    assert missing_causes.status_code == 422
    assert missing_causes.json()["error"]["code"] == "validation_error"
    unlinked = client.post("/api/investigations", json={
        "dataset_id": upload.json()["dataset"]["id"],
        "title": "Cannot create an investigation without an asset",
        "candidate_causes": ["Bearing wear"],
    })
    assert unlinked.status_code == 422
    assert unlinked.json()["error"]["code"] == "dataset_asset_required"


def test_counterfactual_recalculates_real_scores_and_rejects_bad_inputs(phase3_client):
    client, _, _ = phase3_client
    analysis = _create_seeded_analysis(client)
    ref = analysis["hypotheses"][0]["citations"][0]["ref_id"]

    result = client.post("/api/counterfactual/evaluate", json={
        "analysis_id": analysis["id"], "disabled_refs": [ref], "weights": {"rules": 0.6},
    })
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["disabled_refs"] == [ref]
    assert body["original_matches_stored"] is True
    assert body["original"] != body["modified"]

    unknown = client.post("/api/counterfactual/evaluate", json={
        "analysis_id": analysis["id"], "disabled_refs": ["REF-NOT-IN-POOL"],
    })
    assert unknown.status_code == 422
    assert unknown.json()["error"]["code"] == "unsupported_evidence_reference"
    assert client.post("/api/counterfactual/evaluate", json={
        "analysis_id": analysis["id"], "weights": {"surprise": 1},
    }).status_code == 422
    assert client.post("/api/counterfactual/evaluate", json={
        "analysis_id": analysis["id"], "weights": {"temporal": -1},
    }).status_code == 422
    assert client.post("/api/counterfactual/evaluate", json={
        "analysis_id": analysis["id"], "weights": {"temporal": 0, "sensor": 0, "maintenance": 0, "rules": 0},
    }).status_code == 422


def test_ledger_reads_and_reviews_do_not_seal_and_record_hash_tampering_is_detected(phase3_client):
    client, database, _ = phase3_client
    analysis = _create_seeded_analysis(client)
    before = asyncio.run(database[Col.LEDGER].count_documents({"case_id": CASE_ID}))
    source = asyncio.run(database[Col.EVIDENCE].find_one({"case_id": CASE_ID}))
    extra = copy.deepcopy(source)
    extra.update(evidence_id="EV-P3-UNSEALED-001", title="Phase 3 isolated unsealed test record")
    asyncio.run(database[Col.EVIDENCE].insert_one(extra))

    read = client.get(f"/api/ledger/{CASE_ID}")
    assert read.status_code == 200
    assert read.json()["chain_state"] == "UNVERIFIABLE"
    assert read.json()["unsealed_evidence_ids"] == ["EV-P3-UNSEALED-001"]
    assert asyncio.run(database[Col.LEDGER].count_documents({"case_id": CASE_ID})) == before

    for role in ("investigator", "skeptic"):
        review = client.post("/api/agents/reviews", json={
            "analysis_id": analysis["id"], "role": role, "mode": "deterministic",
        })
        assert review.status_code == 201, review.text
        data = review.json()
        assert data["generator"] == "deterministic_fallback"
        assert all(
            client.get(f"/api/rca/records/{ref_id}").status_code == 200
            for statement in data["statements"]
            for ref_id in statement["citations"]
        )
    assert asyncio.run(database[Col.LEDGER].count_documents({"case_id": CASE_ID})) == before

    sealed = client.post(f"/api/ledger/{CASE_ID}/seal")
    assert sealed.status_code == 200, sealed.text
    assert sealed.json()["unsealed_evidence_ids"] == []
    assert sealed.json()["entry_count"] == before + 1
    assert client.get(f"/api/ledger/{CASE_ID}/verify").json()["chain_state"] == "VERIFIED"

    last = asyncio.run(database[Col.LEDGER].find_one({"case_id": CASE_ID}, sort=[("sequence", -1)]))
    corrupted = {**last, "record_hash": "sha256:deliberately-corrupted"}
    asyncio.run(database[Col.LEDGER].replace_one({"id": last["id"]}, corrupted))
    verification = client.get(f"/api/ledger/{CASE_ID}/verify")
    assert verification.status_code == 200
    assert verification.json()["chain_state"] == "MISMATCH"
    assert last["evidence_id"] in verification.json()["mismatched_evidence_ids"]


def test_replay_is_pinned_to_analysis_version_and_historical_rca_excludes_future_citations(phase3_client):
    client, database, _ = phase3_client
    analysis = _create_seeded_analysis(client)
    dataset_id = analysis["dataset_id"]
    second_version = f"{dataset_id}-v2"
    dataset = asyncio.run(database[Col.DATASETS].find_one({"id": dataset_id}))
    second = copy.deepcopy(asyncio.run(database[Col.VERSIONS].find_one({"id": analysis["dataset_version_id"]})))
    second.update(id=second_version, version=2, file_path="unused-v2.csv", original_filename="unused-v2.csv")
    asyncio.run(database[Col.VERSIONS].insert_one(second))
    dataset["current_version"] = 2
    asyncio.run(database[Col.DATASETS].replace_one({"id": dataset_id}, dataset))
    asyncio.run(database[Col.SERIES].insert_one({
        "asset_id": analysis["asset_id"], "dataset_id": "DS-OTHER-VERSION",
        "sensor_key": "leak_test_sensor", "unit": "test", "timestamps": [], "values": [],
    }))
    other_event = copy.deepcopy(asyncio.run(database[Col.MAINTENANCE].find_one({"asset_id": analysis["asset_id"]})))
    other_event.update(
        id="MR-P3-OTHER-VERSION", case_id=None, dataset_version_id=second_version,
        event_type="inspection", description="Must not appear in v1 replay.",
        performed_at="2026-01-14T08:00:00+00:00",
    )
    asyncio.run(database[Col.MAINTENANCE].insert_one(other_event))

    bundle_response = client.get(f"/api/replay/{CASE_ID}")
    assert bundle_response.status_code == 200, bundle_response.text
    bundle = bundle_response.json()
    assert bundle["dataset_version_id"] == analysis["dataset_version_id"]
    assert all(channel["sensor_key"] != "leak_test_sensor" for channel in bundle["sensors"]["channels"])
    assert all(event["ref_id"] != "MR-P3-OTHER-VERSION" for event in bundle["events"])
    assert all(len(channel["values"]) == len(bundle["sensors"]["timestamps"]) for channel in bundle["sensors"]["channels"])

    cutoff = (pd.Timestamp(bundle["trip_at"]) - pd.Timedelta(hours=8)).isoformat()
    historical = client.get(f"/api/replay/{CASE_ID}/rca", params={"t": cutoff, "analysis_id": analysis["id"]})
    assert historical.status_code == 200, historical.text
    result = historical.json()
    assert result["reference_basis"] == "replay_playhead"
    assert result["dataset_version_id"] == analysis["dataset_version_id"]
    assert any("retrospective recomputation" in warning.lower() for warning in result["warnings"])
    cutoff_ts = pd.Timestamp(cutoff)
    assert all(
        pd.Timestamp(citation["observed_at"]) <= cutoff_ts
        for hypothesis in result["hypotheses"]
        for citation in hypothesis["citations"]
        if citation["observed_at"]
    )
    assert not any(
        citation["ref_id"] == "MR-P3-OTHER-VERSION"
        for hypothesis in result["hypotheses"]
        for citation in hypothesis["citations"]
    )


def test_rank_stability_is_repeatable_and_marks_sensitive_rankings(phase3_client):
    client, _, _ = phase3_client
    analysis = _create_seeded_analysis(client)
    request = {"analysis_id": analysis["id"], "trials": 40, "seed": 2026}
    first = client.post("/api/stability/evaluate", json=request)
    second = client.post("/api/stability/evaluate", json=request)
    assert first.status_code == second.status_code == 200
    a, b = first.json(), second.json()
    assert a["leader_changed_fraction"] == b["leader_changed_fraction"]
    assert a["frequencies"] == b["frequencies"]
    assert a["fragile"] is (a["leader_changed_fraction"] >= a["fragility_threshold"])
    assert a["fragility_threshold"] == 0.2
    assert "NOT probabilities" in a["label"]


def test_json_report_is_downloadable_and_fails_closed_on_integrity_errors(phase3_client):
    client, database, _ = phase3_client
    analysis = _create_seeded_analysis(client)
    generated = client.post("/api/reports", json={"case_id": CASE_ID})
    assert generated.status_code == 201, generated.text
    report = generated.json()
    assert report["format"] == "json"
    assert report["status"] == "final"
    assert report["verification_status"] == "verified"

    downloaded = client.get(f"/api/reports/{report['id']}/download")
    assert downloaded.status_code == 200
    document = json.loads(downloaded.content)
    assert document["root_cause_analysis"]["id"] == analysis["id"]
    assert document["resolved_citations"]
    assert document["verification"]["status"] == "verified"

    pdf = client.get(f"/api/reports/{report['id']}/download?format=pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF-") and pdf.content.rstrip().endswith(b"%%EOF")

    evidence = asyncio.run(database[Col.EVIDENCE].find_one({"case_id": CASE_ID}))
    original = copy.deepcopy(evidence)
    evidence["summary"] = "Tampered only inside the isolated Phase 3 test database."
    asyncio.run(database[Col.EVIDENCE].replace_one({"evidence_id": evidence["evidence_id"]}, evidence))
    failed = client.post("/api/reports", json={"case_id": CASE_ID})
    assert failed.status_code == 201
    assert failed.json()["status"] == "draft"
    assert failed.json()["verification_status"] == "failed"
    asyncio.run(database[Col.EVIDENCE].replace_one({"evidence_id": original["evidence_id"]}, original))

    assert client.get("/api/reports").json()["total"] == 2
    assert client.post("/api/reports", json={"case_id": "INV-NOT-FOUND"}).status_code == 404


def test_report_generation_requires_a_stored_analysis(phase3_client):
    client, _, _ = phase3_client
    response = client.post("/api/reports", json={"case_id": CASE_ID})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "report_requires_analysis"


def test_retrieval_evaluator_keeps_fallback_out_of_semantic_metrics(monkeypatch):
    from app.analytics import retrieval_evaluation

    monkeypatch.setattr(hybrid_rag, "_model_ready", lambda _model: (False, "model warming"))
    result = retrieval_evaluation.evaluate_retrieval()
    assert result["synthetic"] is True
    assert result["query_count"] == 15
    assert result["indexed_documents"] == 3
    assert set(result["candidate_ids"]).isdisjoint(result["excluded_ids"])
    assert result["methods"]["tfidf"]["evaluated_queries"] == result["query_count"]
    assert result["methods"]["tfidf"]["metrics"]["recall_at_3"] >= 0
    assert result["scope_filter_checks"]["out_of_scope_records_in_index"] == []
    assert result["scope_filter_checks"]["future_evidence_excluded"] is True
    assert result["scope_filter_checks"]["other_asset_excluded"] is True
    assert result["scope_filter_checks"]["other_version_excluded"] is True
    assert result["citation_integrity_failures"] == []
    for method in ("semantic", "hybrid"):
        assert result["methods"][method]["evaluated_queries"] == 0
        assert result["methods"][method]["fallback_queries_excluded"] == result["query_count"]
        assert result["methods"][method]["metrics"] == {}
        assert result["methods"][method]["leakage_count"] == 0


def test_expanded_synthetic_challenge_set_measures_tfidf_without_scope_leakage():
    from app.analytics import retrieval_evaluation

    result = retrieval_evaluation.evaluate_retrieval(methods=("tfidf",))
    metrics = result["methods"]["tfidf"]
    assert result["query_count"] == 15
    assert metrics["evaluated_queries"] == 15
    assert metrics["metrics"]["recall_at_3"] >= 0
    assert metrics["metrics"]["reciprocal_rank"] >= 0
    assert metrics["leakage_count"] == 0


def test_rca_reports_exact_retrieval_fallback_mode(phase3_client):
    client, _, _ = phase3_client
    analysis = _create_seeded_analysis(client)
    assert analysis["retrieval_mode"] == "tfidf_fallback"
    assert analysis["retrieval_metrics"]["method"] == "tfidf_fallback"
    assert analysis["retrieval_metrics"]["methods_used"] == ["tfidf_fallback"]
