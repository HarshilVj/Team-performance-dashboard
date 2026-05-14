import pandas as pd
import streamlit as st
from pathlib import Path

from team_performance.dashboard.loaders.validators import validate_schema
from team_performance.dashboard.utils.file_utils import get_file_by_month, get_latest_file
from team_performance.dashboard.utils.logger import log_info, log_error, log_warning


@st.cache_data
def _load_data_cached(month_key=None, team="Team (VSC, Stamping)"):
    """
    Internal cached loader — raises plain exceptions (never calls st.stop()).
    st.stop() inside @st.cache_data gets cached and causes a permanent black screen.
    """
    log_info(f"Loading data for {team} (Month: {month_key if month_key else 'Latest'})")

    # Determine which file to load
    if month_key:
        path_str = get_file_by_month(month_key, team)
        if not path_str:
            raise FileNotFoundError(f"Data file not found for {team} in month: {month_key}")
        path = Path(path_str)
    else:
        path_str = get_latest_file(team)
        if not path_str:
            raise FileNotFoundError(f"No {team} data files found. Check your Engine output folder.")
        path = Path(path_str)

    if not path.exists():
        raise FileNotFoundError(f"File path does not exist: {path}")

    log_info(f"Reading Parquet: {path.name}")
    df = pd.read_parquet(path)

    # Validate RAW Parquet schema (raises ValueError if invalid)
    validate_schema(df)
    log_info("Schema validation successful.")

    # Normalize common columns for filtering consistency
    for col in ["shift_type", "empid", "threshold_tenure_days"]:
        if col in df.columns:
            series = df[col]
            if isinstance(series, pd.DataFrame):
                series = series.iloc[:, 0]
            df[col] = (
                series.astype(str).str.strip().str.upper()
                if col != "threshold_tenure_days"
                else series.astype(str).str.strip()
            )

    # Backward compatibility: gracefully initialize any columns introduced in newer
    # ETL versions that may be missing from historical (Jan/Feb/Mar) parquet files.
    NEWER_COLUMNS_DEFAULTS = {
        "WPI": 0.0,
        "Score_Volume": 0.0,
        "Score_EngagePerTicket": 0.0,
        "Productive_Percentage": 0.0,
        "Score_ProductivePercentage": 0.0,
        "engage_trip_per_ticket": 0.0,
    }
    for col, default_val in NEWER_COLUMNS_DEFAULTS.items():
        if col not in df.columns:
            log_warning(f"Column '{col}' missing in dataset (older ETL output). Initializing with default value: {default_val}")
            df[col] = default_val

    log_info(f"Successfully loaded {len(df)} rows.")
    return df


def load_data(month_key=None, team="Team (VSC, Stamping)"):
    """
    Public loader — wraps the cached function and converts exceptions into
    Streamlit error messages + st.stop(), so errors display properly instead
    of causing a permanent black screen.
    """
    try:
        return _load_data_cached(month_key=month_key, team=team)
    except FileNotFoundError as e:
        log_error(str(e))
        st.error(f" Data file not found: {e}")
        st.stop()
    except ValueError as e:
        log_error(str(e))
        st.error(f" Schema validation failed: {e}")
        st.stop()
    except Exception as e:
        log_error(f"Unexpected error loading data: {e}")
        st.exception(e)
        st.stop()
