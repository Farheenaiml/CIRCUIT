"""CSV ingestion validation for the required timestamp and sensor fields."""
import pytest
import pandas as pd

from app.analytics.preprocessing import preprocess
from app.core.errors import AppError
from app.services.ingestion import profile_csv


def test_csv_profile_accepts_timestamp_and_numeric_string_sensor_columns():
    result = profile_csv(b"timestamp,vibration\n2026-01-01T00:00:00Z,1.2\n2026-01-01T00:01:00Z,1.4\n")
    assert result["timestamp_column"] == "timestamp"
    assert result["numeric"] == ["vibration"]


def test_duplicate_timestamps_invalid_rows_and_missing_values_are_handled():
    raw = (
        b"timestamp,vibration\n"
        b"2026-01-01T00:00:00-05:00,1\n"
        b"2026-01-01T00:01:00-05:00,\n"
        b"2026-01-01T00:01:00-05:00,3\n"
        b"2026-01-01T00:02:00-05:00,\n"
        b"2026-01-01T00:03:00-05:00,5\n"
        b"not-a-time,7\n"
    )
    profile = profile_csv(raw)
    frame, lineage = preprocess(profile["df"])

    assert profile["duplicates"] == 1
    assert frame.index.tz is not None
    assert str(frame.index.tz) == "UTC"
    assert frame["vibration"].tolist() == [1.0, 3.0, 4.0, 5.0]
    assert lineage[0].rows_out == 5
    assert lineage[3].rows_out == 4
    assert "interpolated 1" in lineage[4].detail


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b"vibration,temperature\n1.2,90\n1.3,91\n", "no_timestamp_column"),
        (b"timestamp,note\n2026-01-01T00:00:00Z,ok\n2026-01-01T00:01:00Z,ok\n", "no_numeric_sensors"),
        (b"timestamp,vibration\nbad,1.2\ninvalid,1.3\n", "invalid_timestamps"),
    ],
)
def test_csv_profile_rejects_missing_required_data(raw, code):
    with pytest.raises(AppError) as error:
        profile_csv(raw)
    assert error.value.code == code
