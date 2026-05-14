# logic/wpi_compute_trip.py

import pandas as pd
import numpy as np

# Suppress FutureWarning about downcasting
pd.set_option('future.no_silent_downcasting', True)

def compute_wpi_trip(df):
    df = df.copy()

    # -------------------------------
    # SAFETY: numeric conversion
    # -------------------------------
    df["total_ticket_trip_resolve_count"] = pd.to_numeric(
        df["total_ticket_trip_resolve_count"], errors="coerce"
    ).fillna(0).infer_objects(copy=False)

    df["engage_time_seconds"] = pd.to_numeric(
        df["engage_time_seconds"], errors="coerce"
    ).fillna(0).infer_objects(copy=False)

    # -------------------------------
    # COMPUTE ENGAGE PER TRIP
    # -------------------------------
    df["engage_trip_per_ticket"] = (
        df["engage_time_seconds"] / df["total_ticket_trip_resolve_count"].replace(0, np.nan)
    ).fillna(0)



    # -------------------------------
    # NORMALIZATION FUNCTIONS
    # -------------------------------
    def normalize(series):
        min_v, max_v = series.min(), series.max()
        if max_v == min_v:
            return pd.Series(100, index=series.index)
        return ((series - min_v) / (max_v - min_v)) * 100

    def inverse_normalize(series):
        min_v, max_v = series.min(), series.max()
        if max_v == min_v:
            return pd.Series(100, index=series.index)
        return ((max_v - series) / (max_v - min_v)) * 100

    # -------------------------------
    # SCORES
    # -------------------------------
    df["Score_Volume"] = normalize(df["total_ticket_trip_resolve_count"])
    df["Score_EngagePerTicket"] = inverse_normalize(df["engage_trip_per_ticket"])

    # -------------------------------
    # PRODUCTIVE PERCENTAGE
    # Formula: (engage_time_seconds / shift_timing_sec)  100
    # -------------------------------
    if 'engage_time_seconds' in df.columns and 'shift_timing_sec' in df.columns:
        # Calculate Productive_Percentage (avoid division by zero)
        df['Productive_Percentage'] = (
            (df['engage_time_seconds'] / df['shift_timing_sec'].replace(0, np.nan)) * 100
        ).fillna(0).infer_objects(copy=False).round(2)
    else:
        df['Productive_Percentage'] = 0.0

    # -------------------------------
    # NORMALIZE PRODUCTIVE PERCENTAGE FOR WPI
    # -------------------------------
    df["Score_ProductivePercentage"] = normalize(df["Productive_Percentage"])

    # -------------------------------
    # FINAL WPI (NEW WEIGHTS)
    # 40% Volume + 30% Engage + 30% Productive Percentage
    # -------------------------------
    df["WPI"] = (
        df["Score_Volume"] * 0.40 +
        df["Score_EngagePerTicket"] * 0.30 +
        df["Score_ProductivePercentage"] * 0.30
    ).round(2)

    return df

