"""Synthetic pre-trip failure checks for both implemented detector algorithms."""
import numpy as np
import pandas as pd
import pytest

from app.analytics.detectors import detect


@pytest.mark.parametrize(
    ("detector", "threshold"),
    [("robust_z", None), ("isolation_forest", 0.95)],
)
def test_detects_pre_trip_sensor_fault_and_excludes_post_trip(detector, threshold):
    rng = np.random.default_rng(42)
    timestamps = pd.date_range("2026-01-01", periods=180, freq="min", tz="UTC")
    frame = pd.DataFrame(
        {
            "vibration": 2.4 + rng.normal(0, 0.03, len(timestamps)),
            "oil_pressure": 3.1 + rng.normal(0, 0.02, len(timestamps)),
            "temperature": 92 + rng.normal(0, 0.3, len(timestamps)),
        },
        index=timestamps,
    )
    frame.loc[timestamps[90:110], "vibration"] += 0.8
    frame.loc[timestamps[140:], "vibration"] += 1.5
    trip_at = timestamps[140]

    result = detect(frame, detector, threshold, 0.4, trip_at)

    faults = [interval for interval in result.intervals if interval.kind == "fault"]
    assert faults
    assert all(interval.end_idx < 140 for interval in faults)
    assert result.flagged_points > 0


@pytest.mark.parametrize(
    ("detector", "threshold"),
    [("robust_z", None), ("isolation_forest", 0.95)],
)
def test_shutdown_is_separated_from_fault_scoring(detector, threshold):
    rng = np.random.default_rng(7)
    timestamps = pd.date_range("2026-02-01", periods=180, freq="min", tz="UTC")
    frame = pd.DataFrame(
        {
            "vibration": 2.4 + rng.normal(0, 0.03, len(timestamps)),
            "oil_pressure": 3.1 + rng.normal(0, 0.02, len(timestamps)),
            "temperature": 92 + rng.normal(0, 0.3, len(timestamps)),
        },
        index=timestamps,
    )
    frame.loc[timestamps[130:150], :] = 0.0

    result = detect(frame, detector, threshold, 0.4, None)

    shutdowns = [interval for interval in result.intervals if interval.kind == "shutdown"]
    assert shutdowns
    assert result.trip_idx == shutdowns[0].start_idx
    assert not [interval for interval in result.intervals if interval.kind == "fault" and interval.start_idx >= result.trip_idx]


@pytest.mark.parametrize(
    ("detector", "threshold"),
    [("robust_z", None), ("isolation_forest", 0.95)],
)
def test_missing_baseline_channel_is_skipped_without_hiding_a_real_fault(detector, threshold):
    rng = np.random.default_rng(99)
    timestamps = pd.date_range("2026-03-01", periods=180, freq="min", tz="UTC")
    frame = pd.DataFrame(
        {
            "healthy_sensor": 2.4 + rng.normal(0, 0.03, len(timestamps)),
            "mostly_missing_sensor": np.full(len(timestamps), np.nan),
        },
        index=timestamps,
    )
    frame.loc[timestamps[100:], "mostly_missing_sensor"] = 4.0
    frame.loc[timestamps[120:140], "healthy_sensor"] += 0.8

    result = detect(frame, detector, threshold, 0.4, None)

    assert result.analysed == ["healthy_sensor"]
    assert result.skipped == [{
        "sensor": "mostly_missing_sensor",
        "reason": "more than 50% missing in baseline window",
    }]
    assert any(interval.kind == "fault" for interval in result.intervals)
