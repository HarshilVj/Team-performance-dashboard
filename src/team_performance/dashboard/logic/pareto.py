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
           .replace('under', 'Under')
           .title()
           .replace('Under 5S', 'Under 5s')
           .replace('Over 90S', 'Over 90s')
    )

# ---------------------------------------------------------
# CORE SUMMARY LOGIC (UNCHANGED FROM NOTEBOOK)
# ---------------------------------------------------------
def prepare_pareto_data(df):
    total_volume = df[BUCKET_COLS].sum().sum()

    rows = []
    for col in BUCKET_COLS:
        volume = df[col].sum()
        rows.append({
            "Bucket": _bucket_label(col),
            "Volume": volume
        })

    res = pd.DataFrame(rows)

    if total_volume > 0:
        res["Percentage"] = (res["Volume"] / total_volume * 100).round(2)
    else:
        res["Percentage"] = 0.0

    res["Cumulative"] = res["Percentage"].cumsum().round(2)

    return res

def build_pareto_chart(df, view):
    if view == "OT":
        df = df[df["shift_type"] == "OT"]
        title = "Master Pareto Analysis  OT Engagement"
    elif view == "Regular":
        df = df[df["shift_type"] == "REGULAR"]
        title = "Master Pareto Analysis  Regular Engagement"
    else:
        title = "Master Pareto Analysis  Total Engagement"

    pareto_df = prepare_pareto_data(df)

    return title, pareto_df

