"""Reproducible Phase 2 C-201 telemetry and source records for isolated demonstrations."""
import csv
import io
import math
import random
from datetime import datetime, timedelta, timezone

SEED = 20261206
ASSET_ID = "AST-C201"
DATASET_ID = "DS-P2-C201-SYNTH"
CASE_ID = "INV-P2-C201-SYNTH"
TRIP_HOURS = 60.0
START = datetime(2026, 1, 12, tzinfo=timezone.utc)


def trip_at() -> datetime:
    return START + timedelta(hours=TRIP_HOURS)


def build_csv() -> bytes:
    rng = random.Random(SEED)
    output = io.StringIO(newline="")
    columns = ["timestamp", "vibration_nde", "discharge_temp", "oil_pressure",
               "discharge_pressure", "motor_current"]
    writer = csv.DictWriter(output, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    for step in range(72 * 6 + 1):
        hours = step / 6
        ramp = min(1.0, max(0.0, (hours - 30.0) / 30.0))
        post_trip = hours >= TRIP_HOURS
        elapsed = hours - TRIP_HOURS
        row = {
            "timestamp": (START + timedelta(minutes=step * 10)).isoformat(),
            "vibration_nde": 0.18 + 0.012 * rng.gauss(0, 1) if post_trip else 2.4 + 0.10 * rng.gauss(0, 1) + 3.8 * ramp ** 1.7,
            "discharge_temp": 35 + 59 * math.exp(-elapsed / 2.5) if post_trip else 92 + 0.7 * rng.gauss(0, 1) + 11.0 * ramp ** 1.5,
            "oil_pressure": 0.4 if post_trip else 3.1 + 0.035 * rng.gauss(0, 1) - 0.48 * ramp,
            "discharge_pressure": 1.0 if post_trip else 8.2 + 0.05 * rng.gauss(0, 1) - 0.22 * ramp,
            "motor_current": 0.0 if post_trip else 182 + 1.3 * rng.gauss(0, 1) + 10 * ramp,
        }
        writer.writerow({key: value if key == "timestamp" else f"{value:.4f}" for key, value in row.items()})
    return output.getvalue().encode()
