import logging
import yaml
import re
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta, date

from team_performance.engine.loaders.base import CSVLoader
from team_performance.engine.processors.performance import PerformanceProcessor
from team_performance.engine.processors.attendance import AttendanceProcessor
from team_performance.engine.processors.psa import PSAProcessor
from team_performance.engine.processors.sites import SitesProcessor
from team_performance.engine.processors.consolidator import Consolidator
from team_performance.engine.utils.datetime_utils import seconds_to_hhmmss, min_to_hhmm
from team_performance.engine.utils.identity import match_name, normalize_id
from team_performance.engine.processors.wpi_compute import compute_wpi
from team_performance.engine.processors.wpi_compute_trip import compute_wpi_trip
from team_performance.engine.processors.fix_data import fix_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger(__name__)

class PipelineOrchestrator:
    def __init__(self, config_path: str):
        self.config = self._load_config(config_path)
        self.base_dir = Path(self.config['base_dir'])
        self.raw_dir = self._resolve_path(self.config['paths']['raw'])
        self.output_dir = self._resolve_path(self.config['paths']['output'])
        self.batches_dir = self._resolve_path(self.config['paths']['batches'])
        self.month = self.config['month']
        self.year = self.config['year']
        
        # Determine month abbreviation for filename (e.g. "02" -> "Feb")
        try:
            mt = datetime.strptime(str(self.month), "%m")
            self.month_abbr = mt.strftime("%b")
        except:
            self.month_abbr = str(self.month)
        
        # Initialize loaders/processors used by the modern monthly runner.
        self.csv_loader = CSVLoader()
        
        self.consolidator = Consolidator(self.config)
        self.perf_proc = PerformanceProcessor(self.config)
        self.att_proc = AttendanceProcessor(self.config)
        self.psa_proc = PSAProcessor(self.config)
        self.sites_proc = SitesProcessor(self.config)

    def _load_config(self, path: str):
        with open(path, 'r') as f:
            return yaml.safe_load(f)

    def _resolve_path(self, path_value: str) -> Path:
        path = Path(path_value)
        return path if path.is_absolute() else self.base_dir / path

    def run_all(self):
        """Merge prepared monthly DB batches with manual monthly uploads."""
        logger.info(f"Starting End-to-End Pipeline for {self.month}/{self.year}")
        start_date = datetime(int(self.year), int(self.month), 1)
        if int(self.month) == 12:
            end_date = datetime(int(self.year) + 1, 1, 1)
        else:
            end_date = datetime(int(self.year), int(self.month) + 1, 1)

        # --- 1. Consolidate prepared DB performance batches ---
        batch_dir = self.batches_dir
        consolidated_path = self.raw_dir / "team_performance_CONSOLIDATED.csv"
        self.consolidator.consolidate(batch_dir, consolidated_path, year=self.year, month=self.month)

        # --- 2. Load datasets ---
        logger.info("Loading prepared datasets...")
        raw_performance = self.csv_loader.load(consolidated_path)
        raw_attendance = self.csv_loader.load(self.raw_dir / "Attendance_Report.csv")
        raw_psa = self.csv_loader.load(self.raw_dir / "PSA_Report.csv")
        raw_hr = self.csv_loader.load(self.raw_dir / "Employee_info.csv")
        raw_hr.columns = [c.strip() for c in raw_hr.columns]
        raw_hr = self._normalize_hr_columns(raw_hr)

        # --- 4. Process and Merge Core Datasets ---
        logger.info("Processing core datasets...")
        
        # 1. Process Attendance First as the Master Directory Backbone
        attendance_proc_df = self.att_proc.process(raw_attendance)
        
        # Map back user-friendly Employee Name and Department from raw_attendance
        att_meta = raw_attendance.copy()
        att_meta.columns = [c.strip().lower().replace(" ", "_") for c in att_meta.columns]
        att_meta['empid_norm'] = att_meta['emp_id'].apply(normalize_id)
        
        att_meta_clean = att_meta.dropna(subset=['employee_name']).sort_values('sqdate', ascending=False)
        id_to_name = att_meta_clean.groupby('empid_norm')['employee_name'].first().to_dict()
        id_to_dept = att_meta_clean.groupby('empid_norm')['department'].first().to_dict()
        id_to_orig_id = att_meta_clean.groupby('empid_norm')['emp_id'].first().to_dict()
        
        attendance_proc_df['Name'] = attendance_proc_df['empid_norm'].map(id_to_name).fillna("Unknown")
        attendance_proc_df['Department'] = attendance_proc_df['empid_norm'].map(id_to_dept).fillna("Unknown")
        attendance_proc_df['Empid'] = attendance_proc_df['empid_norm'].map(id_to_orig_id).fillna(attendance_proc_df['empid_norm'])
        attendance_proc_df['Empid_norm'] = attendance_proc_df['empid_norm']
        attendance_proc_df['Shift Type'] = attendance_proc_df['shift_type']
        attendance_proc_df['matched_name'] = attendance_proc_df['Name'].astype(str).str.strip().str.lower()
        
        # Filter to Target Departments natively
        target_depts = ["product support - xswift", "annotation", "data science & analytics"]
        attendance_proc_df = attendance_proc_df[attendance_proc_df['Department'].str.strip().str.lower().isin(target_depts)].copy()
        
        # 2. Enrich Backbone strictly with DOJ and Reporting Manager from Employee_info.csv
        hr_lookup = raw_hr.copy()
        hr_lookup['matched_name_hr'] = hr_lookup['Name'].astype(str).str.strip().str.lower()
        hr_names_list = hr_lookup['matched_name_hr'].dropna().unique().tolist()
        
        hr_doj_map = hr_lookup.set_index('matched_name_hr')['Doj'].to_dict()
        hr_mgr_map = hr_lookup.set_index('matched_name_hr')['Reporting Manager'].to_dict()
        
        def resolve_hr_field(row, field_map, default_val=""):
            name_key = row['matched_name']
            if name_key in field_map:
                return field_map[name_key]
            matched = match_name(name_key, hr_names_list)
            if matched and matched in field_map:
                return field_map[matched]
            return default_val

        attendance_proc_df['DOJ'] = attendance_proc_df.apply(lambda r: resolve_hr_field(r, hr_doj_map), axis=1)
        attendance_proc_df['Reporting Manager'] = attendance_proc_df.apply(lambda r: resolve_hr_field(r, hr_mgr_map, "Admin"), axis=1)
        
        report_date = date(int(self.config['year']), int(self.config['month']), 28)
        threshold = self.config.get('tenure_threshold_days', 60)
        from team_performance.engine.utils.datetime_utils import parse_doj
        attendance_proc_df['doj_dt'] = attendance_proc_df['DOJ'].apply(parse_doj)
        attendance_proc_df['tenure_days'] = attendance_proc_df['doj_dt'].apply(
            lambda d: (report_date - d).days if d else 0
        ).clip(lower=0)
        attendance_proc_df['threshold_tenure_days'] = attendance_proc_df['tenure_days'].apply(
            lambda d: f">= {threshold} Days" if d >= threshold else f"< {threshold} Days"
        )
        
        final_df = attendance_proc_df.drop(columns=['shift_type', 'empid_norm']).copy()
        
        # 3. Process Performance
        perf_proc_df = self.perf_proc.process(raw_performance, raw_hr)
        
        # 4. Merge Performance into Backbone via Name and Shift Type
        perf_cols_to_drop = ['Department', 'DOJ', 'Reporting Manager', 'Empid_norm', 'doj_dt', 'tenure_days', 'threshold_tenure_days']
        perf_clean = perf_proc_df.drop(columns=[c for c in perf_cols_to_drop if c in perf_proc_df.columns], errors='ignore')
        
        perf_clean['merge_name_key'] = perf_clean['Employee Name'].astype(str).str.strip().str.lower()
        final_df['merge_name_key'] = final_df['matched_name']
        
        final_df = final_df.merge(
            perf_clean.drop(columns=['Employee Name', 'Name'], errors='ignore'),
            on=['merge_name_key', 'Shift Type'],
            how='left'
        ).drop(columns=['merge_name_key'])
        
        # 5. Fix Identity columns after joins
        final_df['Employee Name'] = final_df['Name']
        final_df['matched_name'] = final_df['Name'].astype(str).str.strip().str.lower()
        
        # Pull AduserId from performance for all rows of the same employee
        # Create an empid -> aduser_id map
        aduser_map = perf_proc_df.dropna(subset=['AduserId']).set_index('Empid_norm')['AduserId'].to_dict()
        final_df['AduserId'] = final_df['AduserId'].fillna(final_df['Empid_norm'].map(aduser_map))
        
        # 6. Process and Merge PSA
        hr_names_annotation = hr_names_list
        psa_df = self.psa_proc.process(raw_psa, valid_names=hr_names_annotation)
        
        final_df = final_df.merge(
            psa_df,
            left_on=["matched_name", "Shift Type"],
            right_on=["matched_name", "shift_type_clean"],
            how="left"
        )
        
        # 6.5 PSA Fallback: If prod_mins is NaN, try to match by name only if the user has only ONE entry in PSA
        # This handles cases where PSA says "NOT OT" (REGULAR) but performance says "OT"
        mask_missing_psa = final_df['prod_mins'].isna()
        if mask_missing_psa.any():
            # Get users with unique PSA productive time entries across all shifts
            psa_total = psa_df.groupby('matched_name')['prod_mins'].sum().reset_index()
            psa_total.columns = ['matched_name', 'prod_mins_total']
            
            # Count how many shifts each user has in the main final_df
            final_user_shift_counts = final_df.groupby('matched_name').size().to_dict()
            
            # Fallback: If a user has only ONE performance row, just give them their total PSA hours
            # OR if they have PSA hours but none matched the current shift
            for idx, row in final_df[mask_missing_psa].iterrows():
                name = row['matched_name']
                total_psa = psa_total[psa_total['matched_name'] == name]['prod_mins_total'].values
                if len(total_psa) > 0 and total_psa[0] > 0:
                    # If this is the ONLY performance row for this user, OR if they have no other matched PSA rows
                    # (To be safe, we only fallback if they have exactly one performance row in total)
                    if final_user_shift_counts.get(name) == 1:
                        final_df.at[idx, 'prod_mins'] = total_psa[0]
                        logger.info(f"PSA Fallback applied for {name}: {total_psa[0]} mins matched to {row['Shift Type']}")

        # --- 4. Final Formatting for Team Performance ---
        final_df["shift_timing_sec"] = final_df["total_shift_sec"].fillna(0)
        final_df["shift_timing"] = final_df["shift_timing_sec"].apply(seconds_to_hhmmss)
        final_df["productive_time"] = final_df["prod_mins"].fillna(0).apply(min_to_hhmm)
        
        # Engagement Metrics (Action & Trips)
        def parse_engage_time_to_seconds(v):
            if pd.isna(v) or not str(v).strip():
                return 0
            nums = list(map(int, re.findall(r"\d+", str(v))))
            if len(nums) >= 2:
                return nums[0] * 3600 + nums[1] * 60
            return 0

        final_df["engage_time_seconds"] = final_df["Engage Time"].apply(parse_engage_time_to_seconds)

        def calc_ratio(n, d):
            try:
                n_val = float(n) if not pd.isna(n) else 0
                d_val = float(d) if not pd.isna(d) else 0
                return round(n_val / d_val, 4) if d_val > 0 else 0.0
            except:
                return 0.0

        final_df["engage_per_ticket(Action)"] = final_df.apply(
            lambda r: calc_ratio(r["engage_time_seconds"], r.get("Total Ticket Resolve Count (Actions)", 0)), axis=1
        )
        final_df["engage_per_ticket(Trips)"] = final_df.apply(
            lambda r: calc_ratio(r["engage_time_seconds"], r.get("Total Ticket Resolve Count (Trips)", 0)), axis=1
        )

        # --- 5. Sites Sub-Pipeline and Merge ---
        logger.info("Starting Sites sub-pipeline...")
        try:
            # Fetch Sites data from API dynamically
            sites_raw = self.sites_proc.fetch_data(start_date, end_date)
            
            # Fallback if API fails or returns empty
            if sites_raw.empty:
                logger.warning("API returned no data, checking for local cache...")
                cache_path = self.raw_dir / "suggestions_final.csv"
                if cache_path.exists():
                    sites_raw = self.csv_loader.load(cache_path)
            
            sites_proc_df = self.sites_proc.process(sites_raw)
            sites_agg = self.sites_proc.aggregate(sites_proc_df)
            
            # Standardize Sites Shift Type for merging
            sites_agg['Shift Type'] = sites_agg['shift_type'].str.upper()
            
            # Fuzzy match sites names with HR names for better merging
            hr_names_lookup = final_df['matched_name'].unique()
            sites_agg['matched_name'] = sites_agg['employee_name_clean'].apply(lambda x: match_name(x, hr_names_lookup))
            
            # Prefix sites columns to avoid naming collisions
            sites_cols = [c for c in sites_agg.columns if c not in ["employee_name_clean", "shift_type", "matched_name", "Shift Type"]]
            sites_rename = {c: f"sites_{c}" for c in sites_cols}
            sites_agg = sites_agg.rename(columns=sites_rename)
            
            logger.info("Merging Sites data into main report...")
            final_df = final_df.merge(
                sites_agg[['matched_name', 'Shift Type'] + list(sites_rename.values())],
                on=["matched_name", "Shift Type"],
                how="left"
            )
            
            # Recalculate sites engagement ratios (Action)
            final_df["sites_engage_per_ticket"] = final_df.apply(
                lambda r: calc_ratio(r.get("sites_engage_time_seconds", 0), r.get("sites_total_ticket_resolve_count", 0)), axis=1
            )
            
        except Exception as e:
            logger.warning(f"Sites sub-pipeline failed or skipped: {e}")

        # --- 6. Post-Merge Filtering ---
        # For sites export: keep rows that have ANY metric (DB or API)
        metric_cols_all = [
            "total_shift_sec", "attendance_days", "Total Ticket Resolve Count (Actions)", 
            "Total Ticket Resolve Count (Trips)", "sites_total_ticket_resolve_count"
        ]
        mask_any_data = final_df[metric_cols_all].fillna(0).sum(axis=1) > 0
        final_df = final_df[mask_any_data].copy()
        
        # For main final.csv: ONLY employees with actual DB data (AduserId from SQL)
        # AduserId is populated only when performance data exists from the database
        final_df_db = final_df[final_df["AduserId"].notna()].copy()



        # --- 6. Export Unified Team Performance Report ---
        # Define base column order (Historical 76 columns)
        base_cols = [
            "AduserId", "Empid", "Employee Name", "Shift Type", "Department", "DOJ",
            "total_shift_sec", "attendance_days", "shift_timing_sec", "shift_timing",
            "productive_time", "engage_time_seconds", "tenure_days", "threshold_tenure_days",
            "engage_per_ticket(Action)", "engage_per_ticket(Trips)",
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
        
        # Add Sites columns to the end
        sites_metric_cols = [c for c in final_df.columns if c.startswith("sites_")]
        cols_order = base_cols + sorted(sites_metric_cols)
        
        # Fill missing columns for strict alignment (on both dataframes)
        for c in cols_order:
            if c not in final_df.columns:
                final_df[c] = ""
            if c not in final_df_db.columns:
                final_df_db[c] = ""
        
        # Format Output - Only employees with DB data (Annotation dept)
        final_export = final_df_db[final_df_db["Department"].str.strip().str.lower() == "annotation"].copy()
        final_export["AduserId"] = final_export["AduserId"].astype(str).str.replace(r'\.0$', '', regex=True).replace('nan', '')
        final_export = final_export.fillna(0)
        final_export = final_export[base_cols]
        # Apply dashboard transformations at the engine layer (Silver -> Gold)
        final_export = fix_data(final_export)
        final_export = compute_wpi(final_export)
        final_export = compute_wpi_trip(final_export)

        output_path = self.output_dir / f"final({self.month_abbr}-{self.year}).parquet"
        
        # Ensure directory exists
        output_path.parent.mkdir(parents=True, exist_ok=True)
        final_export.to_parquet(output_path, index=False)
        logger.info(f"Unified Team Performance report exported to {output_path}")

        # --- 7. Export Sites Final Report ---
        try:
            # The sites dashboard analysis uses engage_userid as the AduserId
            # Filter first to ONLY include rows with actual sites activity
            sites_mask = final_df["sites_total_ticket_resolve_count"].fillna(0) > 0
            sites_export_df = final_df[sites_mask].copy()
            
            # Create a robust AduserId map from both Performance and Sites data
            # First from sites data which is primary for this report
            sites_aduser_map = {}
            if "sites_engage_userid" in sites_export_df.columns:
                sites_aduser_map = sites_export_df.dropna(subset=["sites_engage_userid"]).set_index("Empid_norm")["sites_engage_userid"].to_dict()
            
            # Use sites ID if available, otherwise use SQL AduserId
            def get_final_aduser(row):
                empid = row["Empid_norm"]
                if empid in sites_aduser_map:
                    return sites_aduser_map[empid]
                return row["AduserId"]

            sites_export_df["AduserId"] = sites_export_df.apply(get_final_aduser, axis=1)
            sites_export_df["AduserId"] = sites_export_df["AduserId"].astype(str).str.replace(r'\.0$', '', regex=True).replace('nan', '')
            
            # Map Sites engagement time to Engage Time and format as HH:MM:SS
            if "sites_engage_time_seconds" in sites_export_df.columns:
                sites_export_df["Engage Time"] = sites_export_df["sites_engage_time_seconds"].apply(seconds_to_hhmmss)
                # Also populate engage_time_seconds with the sites value for this report
                sites_export_df["engage_time_seconds"] = sites_export_df["sites_engage_time_seconds"].round(0).astype(int)

            sites_cols_order = [
                "AduserId", "Empid", "Employee Name", "Shift Type", "Department", "DOJ",
                "total_shift_sec", "attendance_days", "shift_timing_sec", "shift_timing",
                "productive_time", "engage_time_seconds", "tenure_days", "threshold_tenure_days",
                "sites_engage_per_ticket", "Engage Time", "sites_total_ticket_resolve_count",
                "sites_engage_under_5s", "sites_engage_5s_to_10s", "sites_engage_10s_to_15s", "sites_engage_15s_to_20s",
                "sites_engage_20s_to_25s", "sites_engage_25s_to_30s", "sites_engage_30s_to_35s", "sites_engage_35s_to_40s",
                "sites_engage_40s_to_45s", "sites_engage_45s_to_50s", "sites_engage_50s_to_55s", "sites_engage_55s_to_60s",
                "sites_engage_60s_to_70s", "sites_engage_70s_to_80s", "sites_engage_80s_to_90s", "sites_engage_over_90s"
            ]
            
            # Clean up column names for final sites report (remove sites_ prefix to match historical)
            sites_final_rename = {c: c.replace("sites_", "") for c in sites_cols_order if c.startswith("sites_")}
            sites_final_rename["sites_engage_per_ticket"] = "engage_per_ticket"
            sites_final_rename["sites_total_ticket_resolve_count"] = "total_ticket_resolve_count"
            
            sites_export = sites_export_df[sites_cols_order].rename(columns=sites_final_rename)
            sites_export = fix_data(sites_export)
            sites_export = compute_wpi(sites_export)
            sites_export = compute_wpi_trip(sites_export)
            
            sites_output_path = self.output_dir / f"final_sites({self.month_abbr}-{self.year}).parquet"
            sites_export.to_parquet(sites_output_path, index=False)
            logger.info(f"Sites-specific final report exported to {sites_output_path}")
        except Exception as e:
            logger.error(f"Failed to export separate sites report: {e}")

        return final_df

    @staticmethod
    def _normalize_hr_columns(df: pd.DataFrame) -> pd.DataFrame:
        """Accept uploaded HR files with either legacy or snake_case headers."""
        normalized_lookup = {
            str(col).strip().lower().replace(" ", "_").replace("-", "_"): col
            for col in df.columns
        }
        rename_map = {}
        canonical_map = {
            "name": "Name",
            "empid": "Empid",
            "department_name": "Department Name",
            "department": "Department Name",
            "reporting_manager": "Reporting Manager",
            "doj": "Doj",
        }

        for normalized, canonical in canonical_map.items():
            source = normalized_lookup.get(normalized)
            if source and source != canonical:
                rename_map[source] = canonical

        result = df.rename(columns=rename_map)
        required = ["Name", "Empid", "Department Name", "Reporting Manager", "Doj"]
        missing = [col for col in required if col not in result.columns]
        if missing:
            raise KeyError(
                "Employee_info.csv is missing required columns after normalization: "
                + ", ".join(missing)
                + f". Available columns: {list(df.columns)}"
            )
        return result

if __name__ == "__main__":
    orchestrator = PipelineOrchestrator("config/config.yaml")
    orchestrator.run_all()

