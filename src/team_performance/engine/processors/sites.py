import logging
import requests
import pandas as pd
import pytz
from datetime import datetime, timedelta
from pathlib import Path

logger = logging.getLogger(__name__)

class SitesProcessor:
    def __init__(self, config: dict):
        self.config = config
        self.api_url = "http://staging.xswift.biz/api/sites/getSuggestionsByUpdateTimeRange"
        self.headers = {
            "User-Agent": "Mozilla/5.0",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "version": "0.1.0",
            "foAdminId": "7186",
            "entryMode": "1",
            "authkey": "eyJhbGciOiJIUzI1NiJ9.eyJpc0N0VXNlciI6dHJ1ZSwibmFtZSI6IkRpdnlhbnNoIFNoYXJtYSIsInRpbWUiOiIyMDI0LTEyLTAzVDE2OjEwOjE0LjQ5NTMxMVoiLCJtb2JpbGVObyI6NzczNzAwMTQ0NSwiaWQiOjY4NiwiZXhwIjoxNzY5NzQ5MDk4LCJpYXQiOjE3Njk2NjI2OTgsImVtYWlsIjoiIiwiZW50cnlNb2RlIjoxfQ.m0R0MaCa7RYy608zW-Rm-YcpdtErOdLFC-kyWKnOOMY"
        }
        self.ist = pytz.timezone('Asia/Kolkata')

    def fetch_data(self, start_date: datetime, end_date: datetime) -> pd.DataFrame:
        """Fetch data from API in chunks."""
        logger.info(f"Fetching Sites data from {start_date} to {end_date}")
        all_dfs = []
        current = self.ist.localize(start_date) if start_date.tzinfo is None else start_date
        target_end = self.ist.localize(end_date) if end_date.tzinfo is None else end_date
        
        while current < target_end:
            chunk_end = min(current + timedelta(days=10), target_end)
            start_utc = current.astimezone(pytz.utc)
            end_utc = chunk_end.astimezone(pytz.utc)
            
            params = {
                "startTime": start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "endTime": end_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
            }
            
            logger.info(f"API Request: {params['startTime']} -> {params['endTime']}")
            try:
                response = requests.get(self.api_url, headers=self.headers, params=params, timeout=30)
                response.raise_for_status()
                json_data = response.json()
                data = json_data.get("data", json_data)
                
                if data:
                    all_dfs.append(pd.DataFrame(data))
                
            except Exception as e:
                logger.error(f"Failed to fetch chunk {params['startTime']}: {e}")
            
            current = chunk_end + timedelta(seconds=1)
            
        return pd.concat(all_dfs, ignore_index=True) if all_dfs else pd.DataFrame()

    def process(self, df_raw: pd.DataFrame) -> pd.DataFrame:
        """Apply business logic and calculate engagement metrics."""
        if df_raw.empty:
            logger.warning("No data to process for Sites.")
            return pd.DataFrame()

        logger.info("Processing Sites engagement metrics...")
        df = df_raw.copy()
        df.columns = df.columns.str.strip().str.lower()
        
        df = df.rename(columns={
            "updateuserid": "engage_userid",
            "updateusername": "engage_username"
        })

        # Time Conversion (ms -> IST)
        df["update_time"] = (
            pd.to_datetime(df["updatetime"], unit="ms", errors="coerce", utc=True)
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None)
        )
        
        df = df.dropna(subset=["engage_userid", "update_time"])
        df = df.sort_values(["engage_userid", "update_time"]).reset_index(drop=True)
        
        # User Name Normalization
        df["engage_username"] = (
            df.groupby("engage_userid")["engage_username"]
              .transform(lambda x: x.ffill().bfill())
        )

        df["work_date"] = df["update_time"].dt.date
        df["next_update_time"] = df.groupby(["engage_userid", "work_date"])["update_time"].shift(-1)
        df["engage_time_seconds"] = (df["next_update_time"] - df["update_time"]).dt.total_seconds()

        # Business Rules (Caps)
        has_site = df["pgsiteid"].notna()
        valid_with_site = has_site & (df["engage_time_seconds"] > 0) & (df["engage_time_seconds"] <= 300)
        valid_without_site = (~has_site) & (df["engage_time_seconds"] > 0) & (df["engage_time_seconds"] <= 30)
        
        df = df[valid_with_site | valid_without_site].copy()

        # Engagement Buckets
        bins = [0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90, float("inf")]
        labels = [
            "engage_under_5s", "engage_5s_to_10s", "engage_10s_to_15s", "engage_15s_to_20s",
            "engage_20s_to_25s", "engage_25s_to_30s", "engage_30s_to_35s", "engage_35s_to_40s",
            "engage_40s_to_45s", "engage_45s_to_50s", "engage_50s_to_55s", "engage_55s_to_60s",
            "engage_60s_to_70s", "engage_70s_to_80s", "engage_80s_to_90s", "engage_over_90s"
        ]
        
        df["engage_bucket"] = pd.cut(df["engage_time_seconds"], bins=bins, labels=labels, right=False)
        
        return df

    def aggregate(self, df_processed: pd.DataFrame) -> pd.DataFrame:
        """Aggregate data for final reporting."""
        if df_processed.empty:
            return pd.DataFrame()

        df = df_processed.copy()
        df["employee_name_clean"] = df["engage_username"].astype(str).str.strip().str.lower()
        
        # Determine Shift Type (Simplified: 09:00 - 18:30 is Regular)
        df["shift_type"] = "OT"
        mask_reg = (df["update_time"].dt.time >= datetime.strptime("09:00:00", "%H:%M:%S").time()) & \
                   (df["update_time"].dt.time <= datetime.strptime("18:30:00", "%H:%M:%S").time())
        df.loc[mask_reg, "shift_type"] = "REGULAR"

        # Aggregates
        grouped = df.groupby(["employee_name_clean", "shift_type"]).agg(
            engage_time_seconds=("engage_time_seconds", "sum"),
            total_ticket_resolve_count=("engage_time_seconds", "count"),
            engage_userid=("engage_userid", "last"),
            engage_username=("engage_username", "last")
        ).reset_index()

        bucket_pivot = df.pivot_table(
            index=["employee_name_clean", "shift_type"],
            columns="engage_bucket",
            values="engage_time_seconds",
            aggfunc="count",
            fill_value=0
        ).reset_index()

        # Ensure all bucket columns exist
        for label in [
            "engage_under_5s", "engage_5s_to_10s", "engage_10s_to_15s", "engage_15s_to_20s",
            "engage_20s_to_25s", "engage_25s_to_30s", "engage_30s_to_35s", "engage_35s_to_40s",
            "engage_40s_to_45s", "engage_45s_to_50s", "engage_50s_to_55s", "engage_55s_to_60s",
            "engage_60s_to_70s", "engage_70s_to_80s", "engage_80s_to_90s", "engage_over_90s"
        ]:
            if label not in bucket_pivot.columns:
                bucket_pivot[label] = 0

        final_agg = grouped.merge(bucket_pivot, on=["employee_name_clean", "shift_type"], how="left")
        
        return final_agg

