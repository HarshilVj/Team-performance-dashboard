import pandas as pd

# ---------------------------------------------------------
# SOURCE OF TRUTH: Engagement Buckets (DO NOT CHANGE)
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

def _bucket_label(col):
    return (
        col.replace('engage_', '')
           .replace('_', ' ')
           .title()
           .replace('S To ', ' sec To ')
           .replace('S', ' sec')
    )

# ---------------------------------------------------------
# CORE 70% THRESHOLD LOGIC (UNCHANGED)
# ---------------------------------------------------------
def get_threshold_info(df, threshold_target=70):
    total_vol = df[BUCKET_COLS].sum().sum()

    if total_vol == 0 or df.empty:
        return "N/A", 0.0, 0

    cumulative_vol = 0

    for col in BUCKET_COLS:
        vol = df[col].sum()
        cumulative_vol += vol
        cumulative_pct = (cumulative_vol / total_vol) * 100

        if cumulative_pct >= threshold_target:
            return (
                _bucket_label(col),
                round(cumulative_pct, 2),
                int(total_vol)
            )

    return "N/A", 0.0, int(total_vol)

# ---------------------------------------------------------
# BUILD FULL REPORT (MATCHES NOTEBOOK)
# ---------------------------------------------------------
def build_threshold_report(df):
    categories = [
        ("Total (Overall)", df),

        ("OT (Overtime)", df[df["shift_type"] == "OT"]),
        ("Regular (Non-OT)", df[df["shift_type"] == "REGULAR"]),

        ("Tenure  60 Days", df[df["threshold_tenure_days"] == ">= 60 Days"]),
        ("Tenure < 60 Days", df[df["threshold_tenure_days"] == "< 60 Days"]),

        (
            "Tenure  60 Days | OT",
            df[
                (df["threshold_tenure_days"] == ">= 60 Days") &
                (df["shift_type"] == "OT")
            ]
        ),
        (
            "Tenure  60 Days | Regular",
            df[
                (df["threshold_tenure_days"] == ">= 60 Days") &
                (df["shift_type"] == "REGULAR")
            ]
        ),
        (
            "Tenure < 60 Days | OT",
            df[
                (df["threshold_tenure_days"] == "< 60 Days") &
                (df["shift_type"] == "OT")
            ]
        ),
        (
            "Tenure < 60 Days | Regular",
            df[
                (df["threshold_tenure_days"] == "< 60 Days") &
                (df["shift_type"] == "REGULAR")
            ]
        ),
    ]

    rows = []

    for name, sub_df in categories:
        bucket, pct, total_vol = get_threshold_info(sub_df)

        rows.append({
            "Category": name,
            "Completion Threshold": "70%",
            "Bucket Reached": bucket,
            "Actual Cumulative %": f"{pct:.2f}%",
            "Total Work Volume": total_vol
        })

    return pd.DataFrame(rows)

