# loaders/validators.py

from team_performance.dashboard.config.schema import REQUIRED_COLUMNS


def validate_schema(df):
    """
    Validate the DataFrame schema. Raises ValueError instead of calling st.stop()
    so this is safe to call inside @st.cache_data functions.
    """
    missing = REQUIRED_COLUMNS - set(df.columns)

    if missing:
        raise ValueError(
            "Schema validation failed! The following required columns are missing:\n"
            + "\n".join(sorted(missing))
        )

    # Optional sanity checks
    if (df["total_ticket_resolve_count"] < 0).any():
        raise ValueError("Negative ticket counts detected in total_ticket_resolve_count.")

    if (df["attendance_days"] < 0).any():
        raise ValueError("Negative attendance days detected.")
