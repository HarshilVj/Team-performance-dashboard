from datetime import datetime

import pandas as pd

from team_performance.processing.sql_equivalent import build_sql_equivalent_output


def test_sql_equivalent_basic_action_metrics():
    frames = {
        "state_operations_audits": pd.DataFrame(
            [
                {"id": 1, "aduserid": 10, "trip_id": 100, "action_type": 1, "action_time": datetime(2026, 3, 1, 9, 0, 0)},
                {"id": 2, "aduserid": 10, "trip_id": 101, "action_type": 2, "action_time": datetime(2026, 3, 1, 9, 0, 4)},
                {"id": 3, "aduserid": 10, "trip_id": 102, "action_type": 5, "action_time": datetime(2026, 3, 1, 9, 1, 0)},
            ]
        ),
        "multi_reject": pd.DataFrame(columns=["aduserid", "action_time", "action_type"]),
        "status_logs": pd.DataFrame(columns=["trip_id", "aduserid", "addtime", "status"]),
        "vt_states": pd.DataFrame(columns=["vehicle_trip_id", "has_vehicle_state"]),
        "vehicle_trips": pd.DataFrame([{"id": 100}, {"id": 101}, {"id": 102}]),
        "admin": pd.DataFrame([{"id": 10, "employeename": "Test User"}]),
        "wrong_merge_flags": pd.DataFrame(columns=["source_action_id", "trip_id", "aduserid", "action_time"]),
    }

    result = build_sql_equivalent_output(frames)

    assert len(result) == 1
    row = result.iloc[0]
    assert row["AduserId"] == 10
    assert row["Shift Type"] == "Regular"
    assert row["Total Merged Count (Actions)"] == 1
    assert row["Total Trip Reject Count (Actions)"] == 1
    assert row["Other Actions Count (Actions)"] == 1
    assert row["engage_under_5s"] == 1
