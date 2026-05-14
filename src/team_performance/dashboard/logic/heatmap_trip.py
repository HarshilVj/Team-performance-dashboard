import pandas as pd
import numpy as np
import re

# ---------------------------------------------------------
# 10-SECOND BUCKET GROUPINGS FOR TRIP HEATMAP
# Each tuple: (display_label, [raw 5-sec columns to sum])
# ---------------------------------------------------------
TRIP_BUCKET_10S = [
    ("0-10 sec",   ["engage_trip_under_5s",  "engage_trip_5s_to_10s"]),
    ("10-20 sec",  ["engage_trip_10s_to_15s","engage_trip_15s_to_20s"]),
    ("20-30 sec",  ["engage_trip_20s_to_25s","engage_trip_25s_to_30s"]),
    ("30-40 sec",  ["engage_trip_30s_to_35s","engage_trip_35s_to_40s"]),
    ("40-50 sec",  ["engage_trip_40s_to_45s","engage_trip_45s_to_50s"]),
    ("50-60 sec",  ["engage_trip_50s_to_55s","engage_trip_55s_to_60s"]),
    ("60-70 sec",  ["engage_trip_60s_to_70s"]),
    ("70-80 sec",  ["engage_trip_70s_to_80s"]),
    ("80-90 sec",  ["engage_trip_80s_to_90s"]),
    ("Over 90 sec",["engage_trip_over_90s"]),
]


# ---------------------------------------------------------
# PREPARE HEATMAP MATRICES (TRIP  10-sec buckets)
# ---------------------------------------------------------
def prepare_trip_heatmap_data(sub_df):
    if sub_df.empty:
        return None, None, None, None

    sub_df = sub_df.copy()

    # Build merged 10-sec bucket columns on the dataframe
    merged_cols = []
    labels = []
    for label, raw_cols in TRIP_BUCKET_10S:
        merged_col = f"_trip_bucket_{label}"
        existing = [c for c in raw_cols if c in sub_df.columns]
        if existing:
            sub_df[merged_col] = sub_df[existing].apply(
                pd.to_numeric, errors="coerce"
            ).fillna(0).sum(axis=1)
        else:
            sub_df[merged_col] = 0
        merged_cols.append(merged_col)
        labels.append(label)

    # Use trip ticket count
    if "total_ticket_trip_resolve_count" in sub_df.columns:
        sub_df["total_ticket_trip_resolve_count"] = (
            pd.to_numeric(sub_df["total_ticket_trip_resolve_count"], errors="coerce")
            .fillna(1)
            .astype(int)
        )
    else:
        sub_df["total_ticket_trip_resolve_count"] = sub_df[merged_cols].sum(axis=1)

    # Aggregate per employee
    agg = sub_df.groupby("employee_name")[
        merged_cols + ["total_ticket_trip_resolve_count"]
    ].sum()

    # Percentage matrix (for color)
    pct = (
        agg[merged_cols]
        .div(agg["total_ticket_trip_resolve_count"], axis=0)
        .mul(100)
        .round(1)
        .fillna(0)
    )
    pct.columns = labels

    # Count matrix (for text)
    cnt = agg[merged_cols].astype(int)
    cnt.columns = labels

    totals = agg["total_ticket_trip_resolve_count"].astype(int)

    return pct.sort_index(), cnt.sort_index(), totals.sort_index(), labels

