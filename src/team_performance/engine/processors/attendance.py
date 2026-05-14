import logging
import pandas as pd
import numpy as np
from pathlib import Path
from ..utils.identity import normalize_id

logger = logging.getLogger(__name__)

class AttendanceProcessor:
    def __init__(self, config: dict):
        self.config = config
        self.base_dir = Path(config['base_dir'])
    
    def process(self, attendance_raw: pd.DataFrame) -> pd.DataFrame:
        """
        Process attendance records, calculate shift metrics.
        """
        logger.info("Starting Attendance processing...")
        df = attendance_raw.copy()
        
        # 1. Standardize Columns
        df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
        
        # 2. Filter Statuses
        exclude = ["absent", "fh leave", "leave", "ot - rejected", "sh leave"]
        # Assuming column name is 'work_status' based on previous code view
        if 'work_status' in df.columns:
            df = df[~df['work_status'].str.strip().str.lower().isin(exclude)].copy()
        
        # 3. ID Normalization
        # Use 'emp_id' based on previous file view
        df['empid_norm'] = df['emp_id'].apply(normalize_id)
        
        # 4. Shift Type Classification
        df['shift_type'] = "REGULAR"
        if 'work_status' in df.columns:
            mask_ot = df['work_status'].str.contains(r"\bot\b|overtime", case=False, na=False)
            df.loc[mask_ot, 'shift_type'] = "OT"

        # 5. Date & Time Processing
        # Columns: sqdate, shift_in_time, shift_end_time
        df['sqdate_dt'] = pd.to_datetime(df['sqdate'], errors='coerce')
        df['in_dt'] = pd.to_datetime(df['sqdate_dt'].astype(str) + " " + df['shift_in_time'].astype(str), errors='coerce')
        df['end_dt'] = pd.to_datetime(df['sqdate_dt'].astype(str) + " " + df['shift_end_time'].astype(str), errors='coerce')
        
        # Overnight Handling
        overnight = df['end_dt'] < df['in_dt']
        df.loc[overnight, 'end_dt'] += pd.Timedelta(days=1)
        
        df['shift_seconds'] = (df['end_dt'] - df['in_dt']).dt.total_seconds().fillna(0).clip(lower=0)
        
        # Policy Absent Special Rule (8 hours)
        df.loc[df['work_status'].str.strip().str.lower() == "policy absent", 'shift_seconds'] = 8 * 3600

        # 6. Aggregate
        agg = df.groupby(['empid_norm', 'shift_type'], as_index=False).agg(
            total_shift_sec=('shift_seconds', 'sum'),
            attendance_days=('sqdate_dt', 'count')
        )
        
        logger.info(f"Attendance processing complete. {len(agg)} unique shifts identified.")
        return agg

