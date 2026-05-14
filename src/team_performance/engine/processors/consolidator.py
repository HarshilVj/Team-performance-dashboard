import logging
import pandas as pd
import re
from pathlib import Path

logger = logging.getLogger(__name__)

class Consolidator:
    def __init__(self, config: dict):
        self.config = config
        self.all_columns = [
            "AduserId", "Employee Name", "Shift Type",
            "Total Merged Count (Actions)", "Total Trip Reject Count (Actions)", "Multi Reject Count (Actions)",
            "Total Wrong Merged (Actions)", "Wrong Merged % (Actions)", "High Confidence Count (Actions)",
            "Stamped Count (Actions)", "Low Confidence Count (Actions)", "Reject Stamp Count (Actions)",
            "Total Stamp Count (Actions)", "Unstamp Count (Actions)", "Other Actions Count (Actions)",
            "Engage Time", "engage_under_5s", "engage_5s_to_10s", "engage_10s_to_15s", "engage_15s_to_20s",
            "engage_20s_to_25s", "engage_25s_to_30s", "engage_30s_to_35s", "engage_35s_to_40s",
            "engage_40s_to_45s", "engage_45s_to_50s", "engage_50s_to_55s", "engage_55s_to_60s",
            "engage_60s_to_70s", "engage_70s_to_80s", "engage_80s_to_90s", "engage_over_90s",
            "Total Ticket Resolve Count (Actions)", "Total Merged Count (Trips)", "Total Trip Reject Count (Trips)",
            "Multi Reject Count (Trips)", "Total Wrong Merged (Trips)", "Wrong Merged % (Trips)",
            "High Confidence Count (Trips)", "Stamped Count (Trips)", "Low Confidence Count (Trips)",
            "Reject Stamp Count (Trips)", "Total Stamp Count (Trips)", "Unstamp Count (Trips)",
            "Other Actions Count (Trips)", "trip_engage_under_5s", "trip_engage_5s_to_10s",
            "trip_engage_10s_to_15s", "trip_engage_15s_to_20s", "trip_engage_20s_to_25s",
            "trip_engage_25s_to_30s", "trip_engage_30s_to_35s", "trip_engage_35s_to_40s",
            "trip_engage_40s_to_45s", "trip_engage_45s_to_50s", "trip_engage_50s_to_55s",
            "trip_engage_55s_to_60s", "trip_engage_60s_to_70s", "trip_engage_70s_to_80s",
            "trip_engage_80s_to_90s", "trip_engage_over_90s", "Total Ticket Resolve Count (Trips)"
        ]
        self.sum_columns = [
            "Total Merged Count (Actions)", "Total Trip Reject Count (Actions)", "Multi Reject Count (Actions)",
            "Total Wrong Merged (Actions)", "High Confidence Count (Actions)", "Stamped Count (Actions)",
            "Low Confidence Count (Actions)", "Reject Stamp Count (Actions)", "Unstamp Count (Actions)",
            "Other Actions Count (Actions)", "engage_under_5s", "engage_5s_to_10s", "engage_10s_to_15s",
            "engage_15s_to_20s", "engage_20s_to_25s", "engage_25s_to_30s", "engage_30s_to_35s",
            "engage_35s_to_40s", "engage_40s_to_45s", "engage_45s_to_50s", "engage_50s_to_55s",
            "engage_55s_to_60s", "engage_60s_to_70s", "engage_70s_to_80s", "engage_80s_to_90s",
            "engage_over_90s", "Total Merged Count (Trips)", "Total Trip Reject Count (Trips)",
            "Multi Reject Count (Trips)", "Total Wrong Merged (Trips)", "High Confidence Count (Trips)",
            "Stamped Count (Trips)", "Low Confidence Count (Trips)", "Reject Stamp Count (Trips)",
            "Unstamp Count (Trips)", "Other Actions Count (Trips)", "trip_engage_under_5s",
            "trip_engage_5s_to_10s", "trip_engage_10s_to_15s", "trip_engage_15s_to_20s",
            "trip_engage_20s_to_25s", "trip_engage_25s_to_30s", "trip_engage_30s_to_35s",
            "trip_engage_35s_to_40s", "trip_engage_40s_to_45s", "trip_engage_45s_to_50s",
            "trip_engage_50s_to_55s", "trip_engage_55s_to_60s", "trip_engage_60s_to_70s",
            "trip_engage_70s_to_80s", "trip_engage_80s_to_90s", "trip_engage_over_90s"
        ]

    @staticmethod
    def _safe_int(v):
        try:
            if pd.isna(v): return 0
            return int(float(str(v).strip()))
        except: return 0

    @staticmethod
    def _hhmm_to_minutes(v):
        if pd.isna(v) or not str(v).strip(): return 0
        nums = list(map(int, re.findall(r"\d+", str(v))))
        return nums[0] * 60 + nums[1] if len(nums) >= 2 else 0

    @staticmethod
    def _minutes_to_hhmm(m):
        return f"{int(m // 60):02d}:{int(m % 60):02d}"

    def consolidate(self, batch_dir: Path, output_file: Path, year: str = None, month: str = None):
        """Aggregate batch CSVs for a specific month into a single output file."""
        pattern = f"batch_{year}{month}*.csv" if year and month else "batch_*.csv"
        files = sorted(batch_dir.glob(pattern))
        
        if not files:
            logger.error(f"No batch files found matching {pattern} in {batch_dir}")
            return False

        logger.info(f"Consolidating {len(files)} files...")
        dfs = []
        for f in files:
            df_temp = pd.read_csv(f, dtype=str)
            for col in self.all_columns:
                if col not in df_temp.columns:
                    df_temp[col] = "0"
            dfs.append(df_temp)

        df = pd.concat(dfs, ignore_index=True)
        df["AduserId"] = df["AduserId"].apply(self._safe_int)
        df = df[df["AduserId"] > 0]
        df["Shift Type"] = df["Shift Type"].fillna("Unknown").replace(
            {"REGULAR": "Regular", "regular": "Regular", "OT": "OT", "ot": "OT"}
        )

        for col in self.sum_columns:
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)

        df["_engage_minutes"] = df["Engage Time"].apply(self._hhmm_to_minutes)

        # Aggrgeation Step
        agg_map = {c: "sum" for c in self.sum_columns}
        agg_map["_engage_minutes"] = "sum"
        agg_map["Employee Name"] = "first"

        final = df.groupby(["AduserId", "Shift Type"], as_index=False).agg(agg_map)

        # Post-aggregation cleanup
        final["Engage Time"] = final["_engage_minutes"].apply(self._minutes_to_hhmm)
        final.drop(columns="_engage_minutes", inplace=True)

        # Recalculate resolve counts and percentages 
        # (Using logic from original consolidate.py)
        for pfx in ["(Actions)", "(Trips)"]:
            m_col = f"Total Merged Count {pfx}"
            tr_col = f"Total Trip Reject Count {pfx}"
            wm_col = f"Total Wrong Merged {pfx}"
            wp_col = f"Wrong Merged % {pfx}"
            
            denom = final[m_col] + final[tr_col]
            final[wp_col] = (final[wm_col] / denom.replace(0, 1) * 100).round(2)
            
            hc = f"High Confidence Count {pfx}"
            sc = f"Stamped Count {pfx}"
            lc = f"Low Confidence Count {pfx}"
            rc = f"Reject Stamp Count {pfx}"
            ts = f"Total Stamp Count {pfx}"
            final[ts] = final[hc] + final[sc] + final[lc] + final[rc]
            
            us = f"Unstamp Count {pfx}"
            mr = f"Multi Reject Count {pfx}"
            oa = f"Other Actions Count {pfx}"
            tr = f"Total Ticket Resolve Count {pfx}"
            
            final[tr] = (final[m_col] + final[tr_col] + final[sc] + final[hc] + 
                         final[lc] + final[rc] + final[us] + final[mr] + final[oa])

        final = final[self.all_columns]
        output_file.parent.mkdir(parents=True, exist_ok=True)
        final.to_csv(output_file, index=False)
        logger.info(f"Consolidated file saved: {output_file}")
        return True

