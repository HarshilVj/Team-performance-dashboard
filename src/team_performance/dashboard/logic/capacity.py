import pandas as pd

# ---------------------------------------------------------
# PREPARE CAPACITY VIEW - ABSOLUTE HOURS
# ---------------------------------------------------------
def prepare_capacity_view(df, is_sites=False):
    required_cols = [
        "employee_name",
        "shift_type",
        "attendance_days",
        "productive_score_hours",  # Already absolute hours
        "idle_hours_per_day",
        "engage_time_seconds",  # For engage hours calculation
    ]
    
    # total_ticket_trip_resolve_count is required for non-sites
    if not is_sites:
        required_cols.append("total_ticket_trip_resolve_count")
    else:
        required_cols.append("total_ticket_resolve_count")

    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        # Fallback if columns are missing but we can still proceed
        st_cols = ["total_ticket_resolve_count", "total_ticket_trip_resolve_count"]
        actual_missing = [c for c in missing if c not in st_cols]
        if actual_missing:
            raise ValueError(f"Missing required columns: {actual_missing}")

    out = df.copy()

    # Calculate ABSOLUTE hours (not per-day)
    out["productive_hours"] = out["productive_score_hours"]  # Already total
    out["shift_hours"] = (out["shift_timing_sec"] / 3600).round(2) if "shift_timing_sec" in out.columns else (out["productive_hours"] + (out["idle_hours_per_day"] * out["attendance_days"])).round(2)
    out["idle_hours"] = (out["shift_hours"] - out["productive_hours"]).round(2)
    out["engage_hours"] = (out["engage_time_seconds"] / 3600).round(2)  # Convert to hours
    
    # Calculate PER-DAY metrics for histograms
    out["productive_hours_per_day"] = (out["productive_hours"] / out["attendance_days"]).round(2)
    out["shift_hours_per_day"] = (out["shift_hours"] / out["attendance_days"]).round(2)
    out["engage_hours_per_day"] = (out["engage_hours"] / out["attendance_days"]).round(2)

    # Safety
    out["idle_hours"] = out["idle_hours"].fillna(0)
    out["productive_hours"] = out["productive_hours"].fillna(0)
    out["shift_hours"] = out["shift_hours"].fillna(0)
    out["engage_hours"] = out["engage_hours"].fillna(0)
    out["productive_hours_per_day"] = out["productive_hours_per_day"].fillna(0)
    out["shift_hours_per_day"] = out["shift_hours_per_day"].fillna(0)
    out["engage_hours_per_day"] = out["engage_hours_per_day"].fillna(0)

    # Calculate Productive Percentage using rounded per-day values
    # This matches the manual calculation: (engage_hours_per_day / shift_hours_per_day)  100
    out["productive_percentage_per_day"] = (
        (out["engage_hours_per_day"] / out["shift_hours_per_day"]) * 100
    ).fillna(0).replace([float('inf'), -float('inf')], 0).round(2)

    # Use regular tickets for Sites, trip tickets for others
    ticket_col = "total_ticket_resolve_count" if is_sites else "total_ticket_trip_resolve_count"
    
    if ticket_col in out.columns:
        out["Productive_hours(X_Swift-old)"] = (out[ticket_col] * 30 / 3600).round(2)
        out["Productive_hours(X_Swift-new)"] = (out[ticket_col] * 20 / 3600).round(2)
    else:
        out["Productive_hours(X_Swift-old)"] = 0.0
        out["Productive_hours(X_Swift-new)"] = 0.0

    # Calculate Productive Ratio logic using X_Swift-new as requested by user
    out["Productive Ratio"] = (out["Productive_hours(X_Swift-new)"] / out["engage_hours"].replace(0, float('nan'))).fillna(0).round(2)

    return out[
        [
            "employee_name",
            "shift_type",
            "attendance_days",
            "productive_hours",
            "idle_hours",
            "shift_hours",
            "engage_hours",
            "idle_hours_per_day",
            "productive_hours_per_day",
            "shift_hours_per_day",
            "engage_hours_per_day",
            "productive_percentage_per_day",
            "Productive_hours(X_Swift-old)",
            "Productive_hours(X_Swift-new)",
            "Productive Ratio",
            ticket_col
        ]
    ]

