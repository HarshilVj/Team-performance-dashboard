import pandas as pd
import numpy as np

# ---------------------------------------------------------
# ASSIGN PERCENTILE-BASED WPI CATEGORY (UNCHANGED)
# ---------------------------------------------------------
def assign_wpi_category(df):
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
# Sums ticket counts and time columns across OT + REGULAR,
# then recalculates derived metrics and WPI scores.
# ---------------------------------------------------------
def _aggregate_total(df):
    """
    Compute WPI for the Total view by aggregating raw metrics first,
    then computing a single normalized WPI score (0-100).
    """
    from team_performance.engine.processors.wpi_compute import compute_wpi

    if df.empty:
        return pd.DataFrame(columns=[
            "employee_name", "total_ticket_resolve_count", "engage_time_seconds",
            "productive_score_hours", "Productive_Percentage", "WPI",
            "threshold_tenure_days", "engage_per_ticket", "shift_timing_sec"
        ])

    # 1. Aggregate raw metrics across all shifts (OT + REGULAR)
    # We sum the counters and time durations
    agg_df = df.groupby("employee_name").agg({
        "total_ticket_resolve_count": "sum",
        "engage_time_seconds": "sum",
        "shift_timing_sec": "sum",
        "productive_score_hours": "sum",
        "threshold_tenure_days": "max"  # Tenure days should be consistent per month
    }).reset_index()

    # 2. Add 'shift_type' for compatibility with compute_wpi if needed
    agg_df["shift_type"] = "TOTAL"

    # 3. Handle engage_per_ticket (required by compute_wpi)
    # Calculated as Total Engage / Total Tickets
    agg_df["engage_per_ticket"] = (
        agg_df["engage_time_seconds"] / 
        agg_df["total_ticket_resolve_count"].replace(0, np.nan)
    ).fillna(0)

    # 4. Compute WPI on the aggregated raw data
    # This ensures WPI is normalized between 0-100 for the Total view
    result = compute_wpi(agg_df)

    return result


# ---------------------------------------------------------
# BUILD SHIFT-WISE LEADERBOARD
# ---------------------------------------------------------
def build_wpi_leaderboard(df, shift_type):
    if shift_type == "TOTAL":
        # Aggregate OT + REGULAR rows per employee before ranking
        subset = _aggregate_total(df)
    else:
        subset = df[df["shift_type"] == shift_type].copy()

    if subset.empty:
        return subset

    subset = assign_wpi_category(subset)

    subset = subset.sort_values("WPI", ascending=False).reset_index(drop=True)
    subset.insert(0, "WPI_Rank", subset.index + 1)

    # Create display column for engage_per_ticket in seconds
    subset["engage_per_ticket(sec)"] = subset["engage_per_ticket"].round(2)

    display_cols = [
        "WPI_Rank",
        "employee_name",
        "threshold_tenure_days",
        "total_ticket_resolve_count",
        "engage_per_ticket(sec)",
        "Productive_Percentage",
        "WPI",
        "WPI_Stat_Category",
    ]

    display_cols = [c for c in display_cols if c in subset.columns]

    return subset[display_cols]

