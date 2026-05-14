import pandas as pd

# ---------------------------------------------------------
# SOURCE OF TRUTH: Engagement Buckets (5-second raw cols)
# ---------------------------------------------------------
BUCKET_COLS = [
    'engage_under_5s',
    'engage_5s_to_10s',
    'engage_10s_to_15s',
    'engage_15s_to_20s',
    'engage_20s_to_25s',
    'engage_25s_to_30s',
    'engage_30s_to_35s',
    'engage_35s_to_40s',
    'engage_40s_to_45s',
    'engage_45s_to_50s',
    'engage_50s_to_55s',
    'engage_55s_to_60s',
    'engage_60s_to_70s',
    'engage_70s_to_80s',
    'engage_80s_to_90s',
    'engage_over_90s'
]

# 10-second bucket groupings: (label, [list of raw cols to sum])
BUCKET_10S = [
    ("0 - 10 sec",   ['engage_under_5s', 'engage_5s_to_10s']),
    ("10 - 20 sec",  ['engage_10s_to_15s', 'engage_15s_to_20s']),
    ("20 - 30 sec",  ['engage_20s_to_25s', 'engage_25s_to_30s']),
    ("30 - 40 sec",  ['engage_30s_to_35s', 'engage_35s_to_40s']),
    ("40 - 50 sec",  ['engage_40s_to_45s', 'engage_45s_to_50s']),
    ("50 - 60 sec",  ['engage_50s_to_55s', 'engage_55s_to_60s']),
    ("60 - 70 sec",  ['engage_60s_to_70s']),
    ("70 - 80 sec",  ['engage_70s_to_80s']),
    ("80 - 90 sec",  ['engage_80s_to_90s']),
    ("Over 90 sec",  ['engage_over_90s']),
]

# ---------------------------------------------------------
# CORE DISTRIBUTION LOGIC  10-sec buckets
# ---------------------------------------------------------
def build_engagement_distribution(df):
    total_volume_all = df[BUCKET_COLS].sum().sum()

    rows = []
    for label, cols in BUCKET_10S:
        existing = [c for c in cols if c in df.columns]
        total_vol = int(df[existing].sum().sum()) if existing else 0
        emp_count = int((df[existing].sum(axis=1) > 0).sum()) if existing else 0

        percent = (
            (total_vol / total_volume_all) * 100
            if total_volume_all > 0 else 0
        )

        rows.append({
            "Engagement Bucket": label,
            "Total Volume": total_vol,
            "Employee Count": emp_count,
            "Percentage (%)": round(percent, 2)
        })

    summary_df = pd.DataFrame(rows)
    summary_df["Cumulative Percentage (%)"] = (
        summary_df["Percentage (%)"].cumsum().round(2)
    )
    return summary_df

# ---------------------------------------------------------
# TRIP Engagement Buckets (5-second raw cols)
# ---------------------------------------------------------
TRIP_BUCKET_COLS = [
    'engage_trip_under_5s',
    'engage_trip_5s_to_10s',
    'engage_trip_10s_to_15s',
    'engage_trip_15s_to_20s',
    'engage_trip_20s_to_25s',
    'engage_trip_25s_to_30s',
    'engage_trip_30s_to_35s',
    'engage_trip_35s_to_40s',
    'engage_trip_40s_to_45s',
    'engage_trip_45s_to_50s',
    'engage_trip_50s_to_55s',
    'engage_trip_55s_to_60s',
    'engage_trip_60s_to_70s',
    'engage_trip_70s_to_80s',
    'engage_trip_80s_to_90s',
    'engage_trip_over_90s'
]

# 10-second trip bucket groupings
TRIP_BUCKET_10S = [
    ("0 - 10 sec",   ['engage_trip_under_5s', 'engage_trip_5s_to_10s']),
    ("10 - 20 sec",  ['engage_trip_10s_to_15s', 'engage_trip_15s_to_20s']),
    ("20 - 30 sec",  ['engage_trip_20s_to_25s', 'engage_trip_25s_to_30s']),
    ("30 - 40 sec",  ['engage_trip_30s_to_35s', 'engage_trip_35s_to_40s']),
    ("40 - 50 sec",  ['engage_trip_40s_to_45s', 'engage_trip_45s_to_50s']),
    ("50 - 60 sec",  ['engage_trip_50s_to_55s', 'engage_trip_55s_to_60s']),
    ("60 - 70 sec",  ['engage_trip_60s_to_70s']),
    ("70 - 80 sec",  ['engage_trip_70s_to_80s']),
    ("80 - 90 sec",  ['engage_trip_80s_to_90s']),
    ("Over 90 sec",  ['engage_trip_over_90s']),
]

def build_trip_engagement_distribution(df):
    total_volume_all = df['total_ticket_trip_resolve_count'].sum() if 'total_ticket_trip_resolve_count' in df.columns else df[TRIP_BUCKET_COLS].sum().sum()

    rows = []
    for label, cols in TRIP_BUCKET_10S:
        existing = [c for c in cols if c in df.columns]
        total_vol = int(df[existing].sum().sum()) if existing else 0
        emp_count = int((df[existing].sum(axis=1) > 0).sum()) if existing else 0

        percent = (
            (total_vol / total_volume_all) * 100
            if total_volume_all > 0 else 0
        )

        rows.append({
            "Trip Engagement Bucket": label,
            "Total Volume": total_vol,
            "Employee Count": emp_count,
            "Percentage (%)": round(percent, 2)
        })

    summary_df = pd.DataFrame(rows)

    if not summary_df.empty:
        summary_df["Cumulative Percentage (%)"] = (
            summary_df["Percentage (%)"].cumsum().round(2)
        )

    return summary_df

