# logic/wpi_trip.py

import pandas as pd
import numpy as np

# ---------------------------------------------------------
# ASSIGN PERCENTILE-BASED WPI CATEGORY (UNCHANGED)
# ---------------------------------------------------------
def assign_trip_wpi_category(df):
    if df.empty:
        return df

    df = df.copy()

    # Sort strictly by WPI descending to ensure stable ranking
    # In case of ties, you might want a secondary sort like employee_name or ticket volume
    df = df.sort_values(by=["WPI", "employee_name"], ascending=[False, True]).reset_index(drop=True)

    total_employees = len(df)
    top_count = int(np.ceil(total_employees * 0.15))
    low_count = int(np.ceil(total_employees * 0.35))

    # Initialize all as Core Performer
    df["WPI_Stat_Category"] = "Core Performer "

    # Top performers: index 0 to top_count - 1
    if top_count > 0:
        df.loc[:top_count - 1, "WPI_Stat_Category"] = "Top Performer "

    # Needs Attention: index (total - low_count) to end
    if low_count > 0:
        needs_attention_start_idx = total_employees - low_count
        df.loc[needs_attention_start_idx:, "WPI_Stat_Category"] = "Needs Attention "

    return df


# ---------------------------------------------------------
# AGGREGATE EMPLOYEE ROWS (for TOTAL shift)
# ---------------------------------------------------------
def _aggregate_trip_total(df):
    """
    Compute Trip WPI for the Total view by aggregating raw metrics first,
    then computing a single normalized WPI score (0-100).
    """
    from team_performance.engine.processors.wpi_compute_trip import compute_wpi_trip

    if df.empty:
        return pd.DataFrame(columns=[
            "employee_name", "total_ticket_trip_resolve_count", "engage_time_seconds",
            "productive_score_hours", "Productive_Percentage", "WPI",
            "threshold_tenure_days", "engage_trip_per_ticket", "shift_timing_sec"
        ])

    # 1. Aggregate raw metrics across all shifts (OT + REGULAR)
    agg_df = df.groupby("employee_name").agg({
        "total_ticket_trip_resolve_count": "sum",
        "engage_time_seconds": "sum",
        "shift_timing_sec": "sum",
        "productive_score_hours": "sum",
        "threshold_tenure_days": "max"
    }).reset_index()

    # 2. Add 'shift_type' for compatibility
    agg_df["shift_type"] = "TOTAL"

    # 3. Compute WPI on the aggregated raw data
    # This ensures WPI is normalized between 0-100 for the Total view
    result = compute_wpi_trip(agg_df)

    return result


# ---------------------------------------------------------
# BUILD SHIFT-WISE LEADERBOARD
# ---------------------------------------------------------
def build_trip_wpi_leaderboard(df, shift_type):
    if shift_type == "TOTAL":
        subset = _aggregate_trip_total(df)
    else:
        subset = df[df["shift_type"] == shift_type].copy()

    if subset.empty:
        return subset

    subset = assign_trip_wpi_category(subset)

    subset = subset.sort_values("WPI", ascending=False).reset_index(drop=True)
    subset.insert(0, "WPI_Rank", subset.index + 1)

    subset["engage_trip_per_ticket(sec)"] = subset["engage_trip_per_ticket"].round(2)

    display_cols = [
        "WPI_Rank",
        "employee_name",
        "threshold_tenure_days",
        "total_ticket_trip_resolve_count",
        "engage_trip_per_ticket(sec)",
        "Productive_Percentage",
        "WPI",
        "WPI_Stat_Category",
    ]

    display_cols = [c for c in display_cols if c in subset.columns]

    return subset[display_cols]

