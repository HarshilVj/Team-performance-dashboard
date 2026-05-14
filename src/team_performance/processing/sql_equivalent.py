from __future__ import annotations

import logging
from datetime import time
from pathlib import Path

# pyrefly: ignore [missing-import]
import numpy as np
import pandas as pd

from team_performance.extraction.db import read_frame

logger = logging.getLogger(__name__)


ACTION_BUCKETS = [
    ("engage_under_5s", 0, 5),
    ("engage_5s_to_10s", 5, 10),
    ("engage_10s_to_15s", 10, 15),
    ("engage_15s_to_20s", 15, 20),
    ("engage_20s_to_25s", 20, 25),
    ("engage_25s_to_30s", 25, 30),
    ("engage_30s_to_35s", 30, 35),
    ("engage_35s_to_40s", 35, 40),
    ("engage_40s_to_45s", 40, 45),
    ("engage_45s_to_50s", 45, 50),
    ("engage_50s_to_55s", 50, 55),
    ("engage_55s_to_60s", 55, 60),
    ("engage_60s_to_70s", 60, 70),
    ("engage_70s_to_80s", 70, 80),
    ("engage_80s_to_90s", 80, 90),
    ("engage_over_90s", 90, None),
]

TRIP_BUCKETS = [(f"trip_{name}", low, high) for name, low, high in ACTION_BUCKETS]

OUTPUT_COLUMNS = [
    "AduserId",
    "Employee Name",
    "Shift Type",
    "Total Merged Count (Actions)",
    "Total Trip Reject Count (Actions)",
    "Multi Reject Count (Actions)",
    "Total Wrong Merged (Actions)",
    "Wrong Merged % (Actions)",
    "High Confidence Count (Actions)",
    "Stamped Count (Actions)",
    "Low Confidence Count (Actions)",
    "Reject Stamp Count (Actions)",
    "Total Stamp Count (Actions)",
    "Unstamp Count (Actions)",
    "Other Actions Count (Actions)",
    "Engage Time",
    "engage_under_5s",
    "engage_5s_to_10s",
    "engage_10s_to_15s",
    "engage_15s_to_20s",
    "engage_20s_to_25s",
    "engage_25s_to_30s",
    "engage_30s_to_35s",
    "engage_35s_to_40s",
    "engage_40s_to_45s",
    "engage_45s_to_50s",
    "engage_50s_to_55s",
    "engage_55s_to_60s",
    "engage_60s_to_70s",
    "engage_70s_to_80s",
    "engage_80s_to_90s",
    "engage_over_90s",
    "Total Ticket Resolve Count (Actions)",
    "Total Merged Count (Trips)",
    "Total Trip Reject Count (Trips)",
    "Multi Reject Count (Trips)",
    "Total Wrong Merged (Trips)",
    "Wrong Merged % (Trips)",
    "High Confidence Count (Trips)",
    "Stamped Count (Trips)",
    "Low Confidence Count (Trips)",
    "Reject Stamp Count (Trips)",
    "Total Stamp Count (Trips)",
    "Unstamp Count (Trips)",
    "Other Actions Count (Trips)",
    "trip_engage_under_5s",
    "trip_engage_5s_to_10s",
    "trip_engage_10s_to_15s",
    "trip_engage_15s_to_20s",
    "trip_engage_20s_to_25s",
    "trip_engage_25s_to_30s",
    "trip_engage_30s_to_35s",
    "trip_engage_35s_to_40s",
    "trip_engage_40s_to_45s",
    "trip_engage_45s_to_50s",
    "trip_engage_50s_to_55s",
    "trip_engage_55s_to_60s",
    "trip_engage_60s_to_70s",
    "trip_engage_70s_to_80s",
    "trip_engage_80s_to_90s",
    "trip_engage_over_90s",
    "Total Ticket Resolve Count (Trips)",
]


def _coerce_numeric(frame: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    for column in columns:
        if column in frame.columns:
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def _shift_type(series: pd.Series) -> np.ndarray:
    local_time = series.dt.time
    regular = (local_time >= time(9, 0)) & (local_time < time(18, 30))
    return np.where(regular, "Regular", "OT")


def _format_hhmm(seconds: float | int) -> str:
    if pd.isna(seconds) or seconds <= 0:
        return "00:00"
    minutes_total = int(float(seconds) // 60)
    return f"{minutes_total // 60:02d}:{minutes_total % 60:02d}"


def _ensure_columns(frame: pd.DataFrame, columns: list[str], fill_value=0) -> pd.DataFrame:
    for column in columns:
        if column not in frame.columns:
            frame[column] = fill_value
    return frame


def _bucket_aggregate(
    frame: pd.DataFrame,
    seconds_col: str,
    buckets: list[tuple[str, int, int | None]],
    prefix_cols: list[str],
    require_positive: bool,
) -> pd.DataFrame:
    work = frame[prefix_cols + [seconds_col]].copy()
    for name, low, high in buckets:
        if high is None:
            mask = work[seconds_col] >= low
        elif low == 0 and require_positive:
            mask = (work[seconds_col] > low) & (work[seconds_col] < high)
        else:
            mask = (work[seconds_col] >= low) & (work[seconds_col] < high)
        work[name] = mask.fillna(False).astype(int)

    grouped = work.groupby(prefix_cols, as_index=False)[[name for name, _, _ in buckets]].sum()
    return grouped


def load_raw_directory(raw_dir: Path) -> dict[str, pd.DataFrame]:
    frames: dict[str, pd.DataFrame] = {}
    for path in raw_dir.iterdir():
        if path.suffix.lower() not in {".csv", ".parquet"}:
            continue
        frames[path.stem] = read_frame(path)
    return frames


def build_sql_equivalent_output(frames: dict[str, pd.DataFrame]) -> pd.DataFrame:
    soa = frames.get("state_operations_audits", pd.DataFrame()).copy()
    if soa.empty:
        logger.warning("state_operations_audits raw frame is empty.")
        return pd.DataFrame(columns=OUTPUT_COLUMNS)

    soa = _coerce_numeric(soa, ["id", "aduserid", "trip_id", "action_type"])
    soa["action_time"] = pd.to_datetime(soa["action_time"], errors="coerce")
    soa = soa.dropna(subset=["aduserid", "trip_id", "action_time"]).copy()
    soa = soa.sort_values(["aduserid", "action_time", "id"], kind="mergesort").reset_index(drop=True)
    soa["action_break_seconds"] = soa.groupby("aduserid")["action_time"].diff().dt.total_seconds()
    soa["shift_type"] = _shift_type(soa["action_time"])
    soa["__row_id"] = np.arange(len(soa))

    status = frames.get("status_logs", pd.DataFrame()).copy()
    if not status.empty:
        status = _coerce_numeric(status, ["trip_id", "aduserid", "status"])
        status["action_time"] = pd.to_datetime(status["addtime"], errors="coerce")
        status = status[["trip_id", "aduserid", "action_time", "status"]]

    admin = frames.get("admin", pd.DataFrame()).copy()
    if not admin.empty:
        admin = _coerce_numeric(admin, ["id"])
        admin = admin.rename(columns={"id": "aduserid", "employeename": "Employee Name"})
        admin = admin[["aduserid", "Employee Name"]].drop_duplicates("aduserid")

    vt_states = frames.get("vt_states", pd.DataFrame()).copy()
    state_trip_ids = set()
    if not vt_states.empty and "vehicle_trip_id" in vt_states.columns:
        vt_states = _coerce_numeric(vt_states, ["vehicle_trip_id"])
        state_trip_ids = set(vt_states["vehicle_trip_id"].dropna().tolist())

    vehicle_trips = frames.get("vehicle_trips", pd.DataFrame()).copy()
    valid_trip_ids: set = set()
    if not vehicle_trips.empty and "id" in vehicle_trips.columns:
        vehicle_trips = _coerce_numeric(vehicle_trips, ["id"])
        valid_trip_ids = set(vehicle_trips["id"].dropna().tolist())

    wrong_merge_flags = frames.get("wrong_merge_flags", pd.DataFrame()).copy()
    if not wrong_merge_flags.empty:
        wrong_merge_flags = _coerce_numeric(wrong_merge_flags, ["source_action_id", "trip_id", "aduserid"])
        wrong_merge_flags["action_time"] = pd.to_datetime(wrong_merge_flags["action_time"], errors="coerce")

    multi_reject = _build_multi_reject(frames.get("multi_reject", pd.DataFrame()))
    counted_actions = _build_counted_actions(soa, status, state_trip_ids)
    bucket_agg = _build_action_buckets(counted_actions)
    sem_result = _build_sem_result(soa, status, state_trip_ids, valid_trip_ids, wrong_merge_flags)
    trip_gaps = _build_trip_gaps(soa)
    trip_bucket_agg = _build_trip_buckets(trip_gaps)
    first_actions = _build_first_actions(soa)
    trip_metrics = _build_trip_metrics(
        first_actions,
        status,
        state_trip_ids,
        valid_trip_ids,
        wrong_merge_flags,
        trip_gaps,
    )
    trip_multi_reject = _build_trip_multi_reject(first_actions)

    result = sem_result.copy()
    if not admin.empty:
        result = result.merge(admin, on="aduserid", how="inner")
    else:
        result["Employee Name"] = ""

    result = result.merge(multi_reject, on=["aduserid", "shift_type"], how="left")
    result = result.merge(bucket_agg, on=["aduserid", "shift_type"], how="left")
    result = result.merge(trip_metrics, on=["aduserid", "shift_type"], how="left")
    result = result.merge(trip_multi_reject, on=["aduserid", "shift_type"], how="left")
    result = result.merge(trip_bucket_agg, on=["aduserid", "shift_type"], how="left")

    result = _finalize_result(result)
    return result


def _build_multi_reject(raw: pd.DataFrame) -> pd.DataFrame:
    columns = ["aduserid", "shift_type", "multi_state_rejected"]
    if raw is None or raw.empty:
        return pd.DataFrame(columns=columns)
    frame = raw.copy()
    frame = _coerce_numeric(frame, ["aduserid", "action_type"])
    frame["action_time"] = pd.to_datetime(frame["action_time"], errors="coerce")
    frame = frame[frame["action_type"] == 8].dropna(subset=["aduserid", "action_time"])
    frame["shift_type"] = _shift_type(frame["action_time"])
    return (
        frame.groupby(["aduserid", "shift_type"], as_index=False)
        .size()
        .rename(columns={"size": "multi_state_rejected"})
    )


def _build_counted_actions(soa: pd.DataFrame, status: pd.DataFrame, state_trip_ids: set) -> pd.DataFrame:
    first = soa[soa["action_type"].isin([1, 2, 5, 6, 7, 8])][
        ["id", "aduserid", "shift_type", "action_time", "action_type", "trip_id"]
    ]

    if status.empty:
        status_joined = soa.iloc[0:0].copy()
        status_joined["status"] = pd.Series(dtype="float64")
    else:
        status_joined = soa.merge(status, on=["trip_id", "aduserid", "action_time"], how="inner")

    action4 = status_joined[status_joined["action_type"] == 4].copy()
    action4["has_vehicle_state"] = action4["trip_id"].isin(state_trip_ids)
    second = action4[action4["status"].isin([0, 1, 2])]
    third = action4[(action4["status"] == -1) & (~action4["has_vehicle_state"])]
    fourth = action4[(action4["status"] == -1) & (action4["has_vehicle_state"])]

    counted = pd.concat(
        [
            first[["id", "aduserid", "shift_type", "action_time"]],
            second[["id", "aduserid", "shift_type", "action_time"]],
            third[["id", "aduserid", "shift_type", "action_time"]],
            fourth[["id", "aduserid", "shift_type", "action_time"]],
        ],
        ignore_index=True,
    ).drop_duplicates()

    return counted.sort_values(["aduserid", "shift_type", "action_time", "id"], kind="mergesort")


def _build_action_buckets(counted_actions: pd.DataFrame) -> pd.DataFrame:
    if counted_actions.empty:
        return pd.DataFrame(columns=["aduserid", "shift_type"] + [name for name, _, _ in ACTION_BUCKETS])
    counted_actions = counted_actions.copy()
    counted_actions["counted_break_seconds"] = (
        counted_actions.groupby(["aduserid", "shift_type"])["action_time"].diff().dt.total_seconds()
    )
    return _bucket_aggregate(
        counted_actions,
        "counted_break_seconds",
        ACTION_BUCKETS,
        ["aduserid", "shift_type"],
        require_positive=True,
    )


def _wrong_merge_row_ids(
    frame: pd.DataFrame,
    wrong_merge_flags: pd.DataFrame | None = None,
) -> set:
    if wrong_merge_flags is not None and not wrong_merge_flags.empty and "source_action_id" in wrong_merge_flags.columns:
        source_ids = set(wrong_merge_flags["source_action_id"].dropna().tolist())
        return set(frame.loc[frame["id"].isin(source_ids), "__row_id"].tolist())
    return set()


def _attach_status(frame: pd.DataFrame, status: pd.DataFrame) -> pd.DataFrame:
    if status.empty:
        result = frame.copy()
        result["status"] = np.nan
        return result
    result = frame.merge(status, on=["trip_id", "aduserid", "action_time"], how="left")
    result.loc[result["action_type"] != 4, "status"] = np.nan
    return result


def _build_sem_result(
    soa: pd.DataFrame,
    status: pd.DataFrame,
    state_trip_ids: set,
    valid_trip_ids: set,
    wrong_merge_flags: pd.DataFrame,
) -> pd.DataFrame:
    frame = soa.copy()
    if valid_trip_ids:
        frame = frame[frame["trip_id"].isin(valid_trip_ids)].copy()
    frame = _attach_status(frame, status)
    frame["has_vehicle_state"] = frame["trip_id"].isin(state_trip_ids)
    wrong_ids = _wrong_merge_row_ids(frame, wrong_merge_flags)

    frame["merged_count"] = (frame["action_type"] == 1).astype(int)
    frame["reject_state"] = frame["action_type"].isin([2, 8]).astype(int)
    frame["wrong_merged"] = frame["__row_id"].isin(wrong_ids).astype(int)
    frame["high_confidence"] = ((frame["status"] == 1) & (frame["action_type"] == 4)).astype(int)
    frame["stamped"] = ((frame["status"] == 2) & (frame["action_type"] == 4)).astype(int)
    frame["reject_stamp"] = (
        (frame["status"] == -1) & (frame["action_type"] == 4) & (~frame["has_vehicle_state"])
    ).astype(int)
    frame["low_confidence"] = (
        (frame["status"] == -1) & (frame["action_type"] == 4) & frame["has_vehicle_state"]
    ).astype(int)
    frame["pending"] = ((frame["status"] == 0) & (frame["action_type"] == 4)).astype(int)
    frame["other_action_count"] = frame["action_type"].isin([5, 6, 7]).astype(int)
    frame["engage_seconds"] = np.where(
        frame["action_break_seconds"].notna() & (frame["action_break_seconds"] < 300),
        frame["action_break_seconds"],
        0,
    )

    sum_cols = [
        "merged_count",
        "reject_state",
        "wrong_merged",
        "high_confidence",
        "stamped",
        "reject_stamp",
        "low_confidence",
        "pending",
        "other_action_count",
        "engage_seconds",
    ]
    return frame.groupby(["aduserid", "shift_type"], as_index=False)[sum_cols].sum()


def _build_trip_gaps(soa: pd.DataFrame) -> pd.DataFrame:
    first = (
        soa.groupby(["aduserid", "trip_id"], as_index=False)["action_time"]
        .min()
        .rename(columns={"action_time": "first_action_time"})
    )
    first = first.sort_values(["aduserid", "first_action_time"], kind="mergesort")
    first["shift_type"] = _shift_type(first["first_action_time"])
    first["gap_seconds"] = (
        first.groupby("aduserid")["first_action_time"].diff().dt.total_seconds().apply(np.floor)
    )
    return first


def _build_trip_buckets(trip_gaps: pd.DataFrame) -> pd.DataFrame:
    eligible = trip_gaps[
        trip_gaps["gap_seconds"].notna()
        & (trip_gaps["gap_seconds"] >= 0)
        & (trip_gaps["gap_seconds"] <= 300)
    ].copy()
    if eligible.empty:
        return pd.DataFrame(columns=["aduserid", "shift_type"] + [name for name, _, _ in TRIP_BUCKETS])
    return _bucket_aggregate(
        eligible,
        "gap_seconds",
        TRIP_BUCKETS,
        ["aduserid", "shift_type"],
        require_positive=False,
    )


def _build_first_actions(soa: pd.DataFrame) -> pd.DataFrame:
    ordered = soa.sort_values(["aduserid", "trip_id", "action_time"], kind="mergesort")
    return ordered.drop_duplicates(["aduserid", "trip_id"], keep="first").copy()


def _conditional_nunique(frame: pd.DataFrame, condition: pd.Series, output_col: str) -> pd.DataFrame:
    temp = frame.loc[condition, ["aduserid", "shift_type", "trip_id"]]
    if temp.empty:
        return pd.DataFrame(columns=["aduserid", "shift_type", output_col])
    return temp.groupby(["aduserid", "shift_type"])["trip_id"].nunique().reset_index(name=output_col)


def _build_trip_metrics(
    first_actions: pd.DataFrame,
    status: pd.DataFrame,
    state_trip_ids: set,
    valid_trip_ids: set,
    wrong_merge_flags: pd.DataFrame,
    trip_gaps: pd.DataFrame,
) -> pd.DataFrame:
    eligible_trip_ids = set(
        trip_gaps.loc[
            trip_gaps["gap_seconds"].notna()
            & (trip_gaps["gap_seconds"] >= 0)
            & (trip_gaps["gap_seconds"] <= 300),
            "trip_id",
        ].tolist()
    )
    frame = first_actions[first_actions["trip_id"].isin(eligible_trip_ids)].copy()
    if valid_trip_ids:
        frame = frame[frame["trip_id"].isin(valid_trip_ids)].copy()
    frame = _attach_status(frame, status)
    frame["has_vehicle_state"] = frame["trip_id"].isin(state_trip_ids)
    wrong_ids = _wrong_merge_row_ids(frame, wrong_merge_flags)
    frame["trip_wrong_merged_flag"] = frame["__row_id"].isin(wrong_ids)

    metric_specs = [
        ("trip_merged_count", frame["action_type"] == 1),
        ("trip_reject_state", frame["action_type"].isin([2, 8])),
        ("trip_wrong_merged", frame["trip_wrong_merged_flag"]),
        ("trip_high_confidence", (frame["status"] == 1) & (frame["action_type"] == 4)),
        ("trip_stamped", (frame["status"] == 2) & (frame["action_type"] == 4)),
        (
            "trip_reject_stamp",
            (frame["status"] == -1) & (frame["action_type"] == 4) & (~frame["has_vehicle_state"]),
        ),
        (
            "trip_low_confidence",
            (frame["status"] == -1) & (frame["action_type"] == 4) & frame["has_vehicle_state"],
        ),
        ("trip_pending", (frame["status"] == 0) & (frame["action_type"] == 4)),
        ("trip_other_action_count", frame["action_type"].isin([5, 6, 7])),
    ]

    result = frame[["aduserid", "shift_type"]].drop_duplicates()
    for name, condition in metric_specs:
        result = result.merge(_conditional_nunique(frame, condition, name), on=["aduserid", "shift_type"], how="left")

    return result.infer_objects(copy=False).fillna(0)


def _build_trip_multi_reject(first_actions: pd.DataFrame) -> pd.DataFrame:
    frame = first_actions[first_actions["action_type"] == 8]
    if frame.empty:
        return pd.DataFrame(columns=["aduserid", "shift_type", "trip_multi_state_rejected"])
    return (
        frame.groupby(["aduserid", "shift_type"])["trip_id"]
        .nunique()
        .reset_index(name="trip_multi_state_rejected")
    )


def _safe_pct(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    denom = denominator.replace(0, np.nan)
    return ((numerator / denom) * 100).round(2).fillna(0)


def _finalize_result(result: pd.DataFrame) -> pd.DataFrame:
    numeric_cols = [
        "merged_count",
        "reject_state",
        "multi_state_rejected",
        "wrong_merged",
        "high_confidence",
        "stamped",
        "low_confidence",
        "reject_stamp",
        "pending",
        "other_action_count",
        "trip_merged_count",
        "trip_reject_state",
        "trip_multi_state_rejected",
        "trip_wrong_merged",
        "trip_high_confidence",
        "trip_stamped",
        "trip_low_confidence",
        "trip_reject_stamp",
        "trip_pending",
        "trip_other_action_count",
    ]
    bucket_cols = [name for name, _, _ in ACTION_BUCKETS] + [name for name, _, _ in TRIP_BUCKETS]
    result = _ensure_columns(result, numeric_cols + bucket_cols, 0)
    result[numeric_cols + bucket_cols] = result[numeric_cols + bucket_cols].infer_objects(copy=False).fillna(0)

    output = pd.DataFrame()
    output["AduserId"] = result["aduserid"].astype("Int64")
    output["Employee Name"] = result["Employee Name"]
    output["Shift Type"] = result["shift_type"]
    output["Total Merged Count (Actions)"] = result["merged_count"].astype(int)
    output["Total Trip Reject Count (Actions)"] = result["reject_state"].astype(int)
    output["Multi Reject Count (Actions)"] = result["multi_state_rejected"].astype(int)
    output["Total Wrong Merged (Actions)"] = result["wrong_merged"].astype(int)
    output["Wrong Merged % (Actions)"] = _safe_pct(result["wrong_merged"], result["merged_count"] + result["reject_state"])
    output["High Confidence Count (Actions)"] = result["high_confidence"].astype(int)
    output["Stamped Count (Actions)"] = result["stamped"].astype(int)
    output["Low Confidence Count (Actions)"] = result["low_confidence"].astype(int)
    output["Reject Stamp Count (Actions)"] = result["reject_stamp"].astype(int)
    output["Total Stamp Count (Actions)"] = (
        result["high_confidence"] + result["stamped"] + result["low_confidence"] + result["reject_stamp"]
    ).astype(int)
    output["Unstamp Count (Actions)"] = result["pending"].astype(int)
    output["Other Actions Count (Actions)"] = result["other_action_count"].astype(int)
    output["Engage Time"] = result["engage_seconds"].fillna(0).apply(_format_hhmm)
    for column in [name for name, _, _ in ACTION_BUCKETS]:
        output[column] = result[column].astype(int)
    output["Total Ticket Resolve Count (Actions)"] = (
        result["merged_count"]
        + result["reject_state"]
        + result["stamped"]
        + result["high_confidence"]
        + result["low_confidence"]
        + result["reject_stamp"]
        + result["pending"]
        + result["other_action_count"]
    ).astype(int)

    output["Total Merged Count (Trips)"] = result["trip_merged_count"].astype(int)
    output["Total Trip Reject Count (Trips)"] = result["trip_reject_state"].astype(int)
    output["Multi Reject Count (Trips)"] = result["trip_multi_state_rejected"].astype(int)
    output["Total Wrong Merged (Trips)"] = result["trip_wrong_merged"].astype(int)
    output["Wrong Merged % (Trips)"] = _safe_pct(
        result["trip_wrong_merged"], result["trip_merged_count"] + result["trip_reject_state"]
    )
    output["High Confidence Count (Trips)"] = result["trip_high_confidence"].astype(int)
    output["Stamped Count (Trips)"] = result["trip_stamped"].astype(int)
    output["Low Confidence Count (Trips)"] = result["trip_low_confidence"].astype(int)
    output["Reject Stamp Count (Trips)"] = result["trip_reject_stamp"].astype(int)
    output["Total Stamp Count (Trips)"] = (
        result["trip_high_confidence"]
        + result["trip_stamped"]
        + result["trip_low_confidence"]
        + result["trip_reject_stamp"]
    ).astype(int)
    output["Unstamp Count (Trips)"] = result["trip_pending"].astype(int)
    output["Other Actions Count (Trips)"] = result["trip_other_action_count"].astype(int)
    for column in [name for name, _, _ in TRIP_BUCKETS]:
        output[column] = result[column].astype(int)
    output["Total Ticket Resolve Count (Trips)"] = (
        result["trip_merged_count"]
        + result["trip_reject_state"]
        + result["trip_stamped"]
        + result["trip_high_confidence"]
        + result["trip_low_confidence"]
        + result["trip_reject_stamp"]
        + result["trip_pending"]
        + result["trip_other_action_count"]
    ).astype(int)

    output = _ensure_columns(output, OUTPUT_COLUMNS, 0)
    return output[OUTPUT_COLUMNS].sort_values(["AduserId", "Shift Type"]).reset_index(drop=True)
