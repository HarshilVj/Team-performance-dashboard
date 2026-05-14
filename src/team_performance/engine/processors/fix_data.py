"""
Data Normalization Utility
===========================
Fixes time format inconsistencies in final.csv
AND computes missing capacity columns

Problems Fixed:
1. Time columns contain mixed formats (HH:MM and HH:MM:SS)
2. Missing columns: productive_score_hours, idle_hours_per_day
"""

import pandas as pd
import re
from pathlib import Path


def normalize_time_column(value):
    """
    Convert mixed time formats to consistent HH:MM:SS
    
    Handles:
    - HH:MM:SS  keep as-is
    - HH:MM  convert to HH:MM:00
    - Empty/NaN  keep as-is
    """
    if pd.isna(value) or value == '' or value == '00:00':
        return value
    
    value_str = str(value).strip()
    colon_count = value_str.count(':')
    
    if colon_count == 2:
        return value_str
    elif colon_count == 1:
        return f"{value_str}:00"
    else:
        return value_str


def time_to_hours(value):
    """
    Convert time string (HH:MM or HH:MM:SS) to decimal hours
    
    Examples:
    - "47:17"  47.283 hours
    - "02:02:00"  2.033 hours
    - "00:00"  0.0
    """
    if pd.isna(value) or value == '' or value == '00:00':
        return 0.0
    
    value_str = str(value).strip()
    parts = value_str.split(':')
    
    try:
        if len(parts) == 3:
            # HH:MM:SS
            hours = float(parts[0])
            minutes = float(parts[1])
            seconds = float(parts[2])
            return round(hours + (minutes / 60) + (seconds / 3600), 2)
        elif len(parts) == 2:
            # HH:MM
            hours = float(parts[0])
            minutes = float(parts[1])
            return round(hours + (minutes / 60), 2)
        else:
            return 0.0
    except (ValueError, IndexError):
        return 0.0


def fix_data(df):
    """
    Fix normalization issues and compute missing columns
    
    1. Normalize time formats (HH:MM  HH:MM:SS)
    2. Compute productive_score_hours from 'productive time'
    3. Compute idle_hours_per_day from shift_timing and productive time
    """
    df_clean = df.copy()
    
    # -------------------------------------------------
    # STEP 0: Normalize column names (raw CSV  schema names)
    # -------------------------------------------------
    col_rename_map = {
        # Identity columns
        'Empid':          'empid',
        'Employee Name':  'employee_name',
        'Shift Type':     'shift_type',
        # productive_time renamed for internal time parsing
        'productive_time': 'productive time',
    }
    df_clean = df_clean.rename(columns=col_rename_map)

    # engage_per_ticket  prefer Action variant, fallback to Trips
    if 'engage_per_ticket' not in df_clean.columns:
        if 'engage_per_ticket(Action)' in df_clean.columns:
            df_clean['engage_per_ticket'] = df_clean['engage_per_ticket(Action)']
        elif 'engage_per_ticket(Trips)' in df_clean.columns:
            df_clean['engage_per_ticket'] = df_clean['engage_per_ticket(Trips)']

    # total_ticket_resolve_count  prefer Actions variant, fallback to Trips
    if 'total_ticket_resolve_count' not in df_clean.columns:
        if 'Total Ticket Resolve Count (Actions)' in df_clean.columns:
            df_clean['total_ticket_resolve_count'] = df_clean['Total Ticket Resolve Count (Actions)']
        elif 'Total Ticket Resolve Count (Trips)' in df_clean.columns:
            df_clean['total_ticket_resolve_count'] = df_clean['Total Ticket Resolve Count (Trips)']

    # total_ticket_trip_resolve_count  exclusively Trips variant
    if 'total_ticket_trip_resolve_count' not in df_clean.columns:
        if 'Total Ticket Resolve Count (Trips)' in df_clean.columns:
            df_clean['total_ticket_trip_resolve_count'] = df_clean['Total Ticket Resolve Count (Trips)']
        else:
            # Fallback to 0 if trips volume is not present at all in the raw file
            df_clean['total_ticket_trip_resolve_count'] = 0

    # engage_trip_per_ticket mapping
    if 'engage_trip_per_ticket' not in df_clean.columns and 'engage_per_ticket(Trips)' in df_clean.columns:
        df_clean['engage_trip_per_ticket'] = df_clean['engage_per_ticket(Trips)']

    # -------------------------------------------------
    # STEP 0.5: Normalize Trip Bucket names (trip_engage_*  engage_trip_*)
    # -------------------------------------------------
    trip_bucket_renames = {}
    for col in df_clean.columns:
        if col.startswith('trip_engage_'):
            new_col = col.replace('trip_engage_', 'engage_trip_')
            trip_bucket_renames[col] = new_col
    
    if trip_bucket_renames:
        df_clean = df_clean.rename(columns=trip_bucket_renames)

    # -------------------------------------------------
    # STEP 0.6: Ensure Unique Columns (CRITICAL)
    # Prevents "AttributeError: 'DataFrame' object has no attribute 'str'"
    # -------------------------------------------------
    if df_clean.columns.duplicated().any():
        df_clean = df_clean.loc[:, ~df_clean.columns.duplicated()].copy()

    # -------------------------------------------------
    # STEP 1: Normalize time format (HH:MM  HH:MM:SS)
    # -------------------------------------------------
    time_columns = ['shift_timing', 'productive time']
    
    for col in time_columns:
        if col in df_clean.columns:
            df_clean[col] = df_clean[col].apply(normalize_time_column)
    
    # -------------------------------------------------
    # STEP 2: Compute productive_score_hours
    # -------------------------------------------------
    if 'productive time' in df_clean.columns and 'productive_score_hours' not in df_clean.columns:
        df_clean['productive_score_hours'] = df_clean['productive time'].apply(time_to_hours)
    
    # -------------------------------------------------
    # STEP 3: Compute idle_hours_per_day
    # -------------------------------------------------
    if 'shift_timing' in df_clean.columns and 'idle_hours_per_day' not in df_clean.columns:
        # Convert shift_timing to hours
        df_clean['_shift_hours'] = df_clean['shift_timing'].apply(time_to_hours)
        
        # Get productive hours (already computed or from column)
        if 'productive_score_hours' in df_clean.columns:
            productive_hours = df_clean['productive_score_hours']
        else:
            productive_hours = df_clean['productive time'].apply(time_to_hours)
        
        # Compute idle hours = shift - productive
        df_clean['_idle_hours_total'] = df_clean['_shift_hours'] - productive_hours
        
        # Compute per-day idle hours
        if 'attendance_days' in df_clean.columns:
            # FORCE NUMERIC: Coerce errors to NaN, then fill with 1.0
            # Explicitly cast to float to prevent any object-dtype retention
            attendance = pd.to_numeric(df_clean['attendance_days'], errors='coerce')
            attendance = attendance.fillna(1.0).astype(float)
            
            # Avoid division by zero: replace 0.0 with 1.0 (assuming 0 days = 1 day for normalization context)
            attendance = attendance.replace(0.0, 1.0)
            
            # Ensure _idle_hours_total is also numeric float
            idle_total = pd.to_numeric(df_clean['_idle_hours_total'], errors='coerce').fillna(0.0).astype(float)
            
            df_clean['idle_hours_per_day'] = (idle_total / attendance).round(2)
        else:
            # If no attendance_days, assume 1 day
            df_clean['idle_hours_per_day'] = pd.to_numeric(df_clean['_idle_hours_total'], errors='coerce').fillna(0.0).astype(float).round(2)
        
        # Cleanup temp columns
        df_clean = df_clean.drop(columns=['_shift_hours', '_idle_hours_total'], errors='ignore')
    
    # Handle negative idle hours (data anomalies)
    if 'idle_hours_per_day' in df_clean.columns:
        df_clean['idle_hours_per_day'] = df_clean['idle_hours_per_day'].clip(lower=0)

    # -------------------------------------------------
    # STEP 4: Compute tickets_per_hour
    # tickets / engage_hours  (avoid division by zero)
    # -------------------------------------------------
    if 'tickets_per_hour' not in df_clean.columns:
        if 'total_ticket_resolve_count' in df_clean.columns and 'engage_time_seconds' in df_clean.columns:
            engage_hours = pd.to_numeric(df_clean['engage_time_seconds'], errors='coerce').fillna(0) / 3600
            tickets = pd.to_numeric(df_clean['total_ticket_resolve_count'], errors='coerce').fillna(0)
            df_clean['tickets_per_hour'] = (tickets / engage_hours.replace(0, float('nan'))).round(2).fillna(0)

    return df_clean


def fix_csv_file(input_path="data/final.csv", output_path=None, backup=True):
    """
    Fix normalization issues directly in CSV file
    """
    input_path = Path(input_path)
    
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")
    
    df = pd.read_csv(input_path)
    df_clean = fix_data(df)
    
    if output_path is None:
        output_path = input_path
        if backup:
            backup_path = input_path.with_suffix('.csv.bak')
            if not backup_path.exists():
                df.to_csv(backup_path, index=False)
                print(f" Backup created: {backup_path}")
    
    df_clean.to_csv(output_path, index=False)
    print(f" Data normalized and saved to: {output_path}")
    
    return df_clean


if __name__ == "__main__":
    fix_csv_file()

