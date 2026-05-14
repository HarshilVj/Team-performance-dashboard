import logging
import pandas as pd
from pathlib import Path
from team_performance.engine.utils.identity import match_name

logger = logging.getLogger(__name__)

class PSAProcessor:
    def __init__(self, config: dict):
        self.config = config
    
    def process(self, psa_raw: pd.DataFrame, valid_names: list = None) -> pd.DataFrame:
        """
        Processes productive time from PSA data.
        """
        logger.info("Starting PSA processing...")
        df = psa_raw.copy()
        
        # 1. Normalize Columns
        df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]
        
        # 2. Standardize Employee Name and Shift
        df['employee_name_orig'] = df['employee_name'].astype(str).str.strip()
        df['employee_name_clean'] = df['employee_name_orig'].str.lower()
        
        if valid_names:
            logger.info("Performing name matching for PSA data...")
            df['matched_name'] = df['employee_name_clean'].apply(lambda x: match_name(x, valid_names))
        else:
            df['matched_name'] = df['employee_name_clean']

        df['shift_type_clean'] = df['shift_type'].astype(str).str.strip().str.upper().replace("NOT OT", "REGULAR")
        
        # 3. Productive Time Conversion (Minutes to Float)
        # Using 'productive_time' or fallback to 'productive'
        target_col = 'productive_time' if 'productive_time' in df.columns else 'productive'
        df['prod_mins'] = pd.to_numeric(df[target_col], errors='coerce').fillna(0)
        
        # 4. Aggregate by Matched Name and Shift
        agg = df.groupby(['matched_name', 'shift_type_clean'], as_index=False)['prod_mins'].sum()
        
        logger.info(f"PSA processing complete. {len(agg)} records aggregated.")
        return agg

