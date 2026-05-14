# config/schema.py

REQUIRED_COLUMNS = {
    # Identity
    "empid",
    "employee_name",
    "shift_type",
    "threshold_tenure_days",

    # Volume & efficiency
    "total_ticket_resolve_count",
    "engage_time_seconds",
    "engage_per_ticket",
    "tickets_per_hour",

    # Capacity & utilization
    "attendance_days",
    "productive_score_hours",
    "idle_hours_per_day",

    # WPI
    #"WPI",

    # Engagement buckets (SOURCE OF TRUTH)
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
}

