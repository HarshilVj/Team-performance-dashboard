import logging
from datetime import datetime, date
import pandas as pd

logger = logging.getLogger(__name__)

def parse_doj(value) -> date | None:
    """
    Robustly parse Date of Joining (DOJ) from various string formats.
    Returns None if parsing fails, avoiding pipeline crashes.
    """
    if pd.isna(value):
        return None
    
    s = str(value).strip()
    if not s:
        return None

    # Try common formats
    for fmt in ("%d-%m-%Y", "%d/%m/%Y", "%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    
    # Fallback to pandas built-in parser
    try:
        return pd.to_datetime(s, dayfirst=True).date()
    except Exception as e:
        logger.warning(f"Failed to parse DOJ '{s}': {e}")
        return None

def seconds_to_hhmmss(seconds: int) -> str:
    """Format seconds into HH:MM:SS string."""
    if seconds is None or seconds <= 0:
        return "00:00:00"
    
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    return f"{h:02d}:{m:02d}:{s:02d}"

def min_to_hhmm(m: float) -> str:
    """Format minutes into HH:MM string."""
    if pd.isna(m) or m <= 0:
        return "00:00"
    h = int(m // 60)
    mm = int(m % 60)
    return f"{h:02d}:{mm:02d}"

