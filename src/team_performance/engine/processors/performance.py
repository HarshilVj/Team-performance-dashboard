import logging
import pandas as pd
import numpy as np
from pathlib import Path
from datetime import date
from ..utils.datetime_utils import parse_doj
from ..utils.identity import match_name, normalize_id

logger = logging.getLogger(__name__)

class PerformanceProcessor:
    def __init__(self, config: dict):
        self.config = config
        self.base_dir = Path(config['base_dir'])
        self.report_date = date(int(config['year']), int(config['month']), 28) # Defaulting to end of month-ish
        self.threshold = config.get('tenure_threshold_days', 60)
        
    def process(self, perf_raw: pd.DataFrame, hr_raw: pd.DataFrame) -> pd.DataFrame:
        """
        Enrich performance data with HR information and calculate metrics.
        """
        logger.info("Starting Performance enrichment...")
        
        # 1. Filter HR Data (Target departments)
        hr_df = hr_raw.copy()
        if 'Department Name' in hr_df.columns:
            target_depts = ["product support - xswift", "annotation", "data science & analytics"]
            hr_df = hr_df[hr_df['Department Name'].str.strip().str.lower().isin(target_depts)]
        
        hr_df['employee_name_clean'] = hr_df['Name'].astype(str).str.strip().str.lower()
        hr_names = hr_df['employee_name_clean'].dropna().unique()

        # 2. Normalize Names in Performance Data for matching
        perf_df = perf_raw.copy()
        perf_df['employee_name_orig'] = perf_df['Employee Name'].astype(str).str.strip()
        perf_df['employee_name_clean'] = perf_df['employee_name_orig'].str.lower()
        
        # 3. Merge Performance into HR Data
        # First, match performance names to HR names
        perf_df['matched_name_hr'] = perf_df['employee_name_clean'].apply(lambda x: match_name(x, hr_names))
        
        # Merge Performance data onto HR (Left join)
        # Note: multiple shifts in performance will create multiple rows here
        final_df = hr_df[['Name', 'Empid', 'Department Name', 'Reporting Manager', 'Doj', 'employee_name_clean']].merge(
            perf_df.drop(columns=['employee_name_clean']),
            left_on='employee_name_clean',
            right_on='matched_name_hr',
            how='left',
            suffixes=('', '_perf')
        )

        # 4. Standardize Identity - Override name with HR name
        final_df['Employee Name'] = final_df['Name']
        final_df = final_df.rename(columns={
            'Department Name': 'Department', 
            'Doj': 'DOJ',
            'Reporting Manager': 'Reporting Manager'
        })
        final_df['Empid_norm'] = final_df['Empid'].apply(normalize_id)
        
        # Ensure Shift Type is standardized for further merging
        if 'Shift Type' in final_df.columns:
            final_df['Shift Type'] = final_df['Shift Type'].str.strip().str.upper().replace("NOT OT", "REGULAR")
        
        # 5. Tenure Calculations (Robust)
        logger.info(f"Calculating tenure for report date: {self.report_date}")
        final_df['doj_dt'] = final_df['DOJ'].apply(parse_doj)
        final_df['tenure_days'] = final_df['doj_dt'].apply(
            lambda d: (self.report_date - d).days if d else 0
        ).clip(lower=0)
        
        final_df['threshold_tenure_days'] = final_df['tenure_days'].apply(
            lambda d: f">= {self.threshold} Days" if d >= self.threshold else f"< {self.threshold} Days"
        )

        # 6. Placeholder for engagement calculations (requires attendance merge later)
        # Note: final(Feb-2026) columns: engage_per_ticket(Action), engage_per_ticket(Trips)
        
        logger.info(f"Performance processing complete. {len(final_df)} records matched.")
        return final_df

