"""HTTP-level fault injection checks using only in-memory synthetic signals."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_error_handlers
from app.services.benchmark import router


@pytest.mark.parametrize(
    "fault_type",
    ["bearing_wear", "lubricant_degradation", "sensor_drift", "filter_fouling"],
)
def test_fault_scenarios_run_both_production_detectors(fault_type, allow_loopback_test_client_sockets):
    application = FastAPI()
    application.include_router(router, prefix="/api")
    register_error_handlers(application)
    with TestClient(application) as client:
        response = client.post("/api/benchmark/evaluate", json={"fault_type": fault_type, "seed": 2026})
        assert response.status_code == 200, response.text
        result = response.json()

        assert result["synthetic"] is True
        assert result["seed"] == 2026
        assert result["row_count"] == 420
        assert {item["detector"] for item in result["results"]} == {"robust_z", "isolation_forest"}
        assert all(item["f1"] > 0 and item["recall"] > 0 for item in result["results"])
        assert all(
            interval["end"] < result["trip_at"]
            for item in result["results"]
            for interval in item["fault_intervals"]
        )

        repeated = client.post("/api/benchmark/evaluate", json={"fault_type": fault_type, "seed": 2026})
        assert repeated.status_code == 200
        assert repeated.json()["scenario_id"] == result["scenario_id"]
        assert repeated.json()["results"] == result["results"]


def test_fault_injection_rejects_duplicate_or_unknown_detectors(allow_loopback_test_client_sockets):
    application = FastAPI()
    application.include_router(router, prefix="/api")
    register_error_handlers(application)
    with TestClient(application) as client:
        duplicate = client.post("/api/benchmark/evaluate", json={
            "fault_type": "sensor_drift",
            "detectors": ["robust_z", "robust_z"],
        })
        assert duplicate.status_code == 422
        assert duplicate.json()["error"]["code"] == "duplicate_detectors"
        unknown = client.post("/api/benchmark/evaluate", json={
            "fault_type": "unknown_fault",
        })
        assert unknown.status_code == 422
