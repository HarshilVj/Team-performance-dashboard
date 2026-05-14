"""
Multi-Month Comparison Logic
=============================
Calculate month-over-month changes and trends
"""

import pandas as pd
import numpy as np
from team_performance.dashboard.loaders.load_data import _load_data_cached
from team_performance.dashboard.utils.file_utils import get_available_data_files
from team_performance.dashboard.logic.pareto import prepare_pareto_data, BUCKET_COLS


def load_multiple_months(month_keys, team="Team (VSC, Stamping)"):
    """
    Load data for multiple months and specific team.
    Note: No @st.cache_data here — each individual month is already cached
    by _load_data_cached, so this wrapper stays cache-free to avoid
    permanently caching any exception that might occur.
    """
    data = {}
    for month_key in month_keys:
        df = _load_data_cached(month_key=month_key, team=team)
        data[month_key] = df

    return data


def aggregate_for_total(df):
    """
    Collapse OT + REGULAR rows into one row per employee for TOTAL view.
    Sums ticket counts and time columns, then recomputes derived metrics and WPI.
    """
    df = df.copy()

    sum_cols = [c for c in [
        "total_ticket_resolve_count",
        "engage_time_seconds",
        "productive_score_hours",
        "shift_timing_sec",
    ] if c in df.columns]

    first_cols = [c for c in df.columns if c not in sum_cols + ["employee_name"]]

    agg_dict = {c: "sum" for c in sum_cols}
    agg_dict.update({c: "first" for c in first_cols})

    grouped = df.groupby("employee_name", as_index=False).agg(agg_dict)

    # Recalculate engage_per_ticket
    if "engage_time_seconds" in grouped.columns and "total_ticket_resolve_count" in grouped.columns:
        grouped["engage_per_ticket"] = (
            grouped["engage_time_seconds"] /
            grouped["total_ticket_resolve_count"].replace(0, np.nan)
        ).fillna(0).round(2)

    # Recalculate Productive_Percentage
    if "engage_time_seconds" in grouped.columns and "shift_timing_sec" in grouped.columns:
        grouped["Productive_Percentage"] = (
            grouped["engage_time_seconds"] / grouped["shift_timing_sec"].replace(0, np.nan) * 100
        ).fillna(0).round(2)

    # Recalculate WPI scores
    def normalize(series):
        mn, mx = series.min(), series.max()
        if mx == mn:
            return pd.Series(100.0, index=series.index)
        return ((series - mn) / (mx - mn)) * 100

    def inverse_normalize(series):
        mn, mx = series.min(), series.max()
        if mx == mn:
            return pd.Series(100.0, index=series.index)
        return ((mx - series) / (mx - mn)) * 100

    if "total_ticket_resolve_count" in grouped.columns:
        grouped["Score_Volume"] = normalize(grouped["total_ticket_resolve_count"])
    if "engage_per_ticket" in grouped.columns:
        grouped["Score_EngagePerTicket"] = inverse_normalize(grouped["engage_per_ticket"])
    if "Productive_Percentage" in grouped.columns:
        grouped["Score_ProductivePercentage"] = normalize(grouped["Productive_Percentage"])

    grouped["WPI"] = (
        grouped.get("Score_Volume", 0) * 0.40 +
        grouped.get("Score_EngagePerTicket", 0) * 0.30 +
        grouped.get("Score_ProductivePercentage", 0) * 0.30
    ).round(2)

    return grouped


def calculate_aggregate_metrics(df):
    """
    Calculate aggregate-level summary metrics
    
    Returns:
        Dict with key metrics
    """
    # Productive % (WPI): engage_hours / shift_hours * 100
    total_engage_sec  = df['engage_time_seconds'].sum() if 'engage_time_seconds' in df.columns else 0
    total_shift_sec   = df['shift_timing_sec'].sum() if 'shift_timing_sec' in df.columns else 0
    productive_pct    = round((total_engage_sec / total_shift_sec * 100), 2) if total_shift_sec > 0 else 0

    # Total Engage Hours = engage_time_seconds / 3600
    total_tickets_val = int(df['total_ticket_resolve_count'].sum())
    total_engage_hrs  = round(total_engage_sec / 3600, 2) if total_engage_sec > 0 else 0

    return {
        'total_tickets': total_tickets_val,
        'avg_wpi': round(df['WPI'].mean(), 2),
        'avg_engage_per_ticket': round(df['engage_per_ticket'].mean(), 2),
        'total_engage_hours': total_engage_hrs,
        'total_productive_hours': productive_pct,
        'employee_count': len(df),
        'top_performers': int((df['WPI'] >= df['WPI'].quantile(0.85)).sum()),
        'needs_attention': int((df['WPI'] < df['WPI'].quantile(0.35)).sum())
    }


def calculate_delta(old_val, new_val):
    """
    Calculate delta and percentage change
    
    Returns:
        Dict with 'delta', 'percent', 'trend'
    """
    delta = new_val - old_val
    
    if old_val != 0:
        percent = (delta / old_val) * 100
    else:
        percent = 0 if delta == 0 else 100
    
    if delta > 0:
        trend = ""
    elif delta < 0:
        trend = ""
    else:
        trend = ""
    
    return {
        'delta': delta,
        'percent': round(percent, 2),
        'trend': trend
    }


def compare_months(df_old, df_new):
    """
    Compare two months and calculate deltas
    
    Returns:
        Dict with comparison results
    """
    old_metrics = calculate_aggregate_metrics(df_old)
    new_metrics = calculate_aggregate_metrics(df_new)
    
    comparisons = {}
    
    for key in old_metrics.keys():
        old_val = old_metrics[key]
        new_val = new_metrics[key]
        
        comparisons[key] = {
            'old': old_val,
            'new': new_val,
            **calculate_delta(old_val, new_val)
        }
    
    return comparisons


def get_employee_comparison(df_old, df_new, metric='WPI'):
    """
    Compare employee-level metrics across months
    
    Args:
        df_old: Old month DataFrame
        df_new: New month DataFrame
        metric: Metric to compare (default: 'WPI')
    
    Returns:
        DataFrame with comparison
    """
    # Select relevant columns - include employee_name from BOTH dataframes
    old_cols = ['empid', 'employee_name', metric]
    new_cols = ['empid', 'employee_name', metric]
    
    df_old_subset = df_old[old_cols].copy()
    df_new_subset = df_new[new_cols].copy()
    
    # Rename for clarity
    df_old_subset = df_old_subset.rename(columns={
        'employee_name': 'employee_name_old',
        metric: f'{metric}_old'
    })
    df_new_subset = df_new_subset.rename(columns={
        'employee_name': 'employee_name_new',
        metric: f'{metric}_new'
    })
    
    # Merge on employee ID
    merged = pd.merge(
        df_old_subset,
        df_new_subset,
        on='empid',
        how='outer'
    )
    
    # Coalesce employee names (use new if available, otherwise old)
    merged['employee_name'] = merged['employee_name_new'].fillna(merged['employee_name_old'])
    
    # Drop temporary name columns
    merged = merged.drop(columns=['employee_name_old', 'employee_name_new'])
    
    # Fill NaN (employee not present in both months)
    merged[f'{metric}_old'] = merged[f'{metric}_old'].fillna(0)
    merged[f'{metric}_new'] = merged[f'{metric}_new'].fillna(0)
    
    # Calculate delta
    merged['delta'] = merged[f'{metric}_new'] - merged[f'{metric}_old']
    merged['percent_change'] = merged.apply(
        lambda row: calculate_delta(row[f'{metric}_old'], row[f'{metric}_new'])['percent'],
        axis=1
    )
    
    # Trend indicator
    merged['trend'] = merged['delta'].apply(
        lambda x: '' if x > 0 else ('' if x < 0 else '')
    )
    
    # Sort by absolute delta (biggest changes first)
    merged['abs_delta'] = merged['delta'].abs()
    merged = merged.sort_values('abs_delta', ascending=False)
    merged = merged.drop(columns=['abs_delta'])
    
    return merged


def get_top_improvers(df_old, df_new, metric='WPI', top_n=10):
    """
    Get employees with biggest improvements
    
    Returns:
        DataFrame with top improvers (only employees in BOTH months)
    """
    comparison = get_employee_comparison(df_old, df_new, metric)
    
    # Filter to only employees who exist in BOTH months (exclude new hires)
    # If old WPI is 0, they're new employees
    comparison = comparison[comparison[f'{metric}_old'] > 0]
    
    # Filter to only improvements (delta > 0)
    improvers = comparison[comparison['delta'] > 0].copy()
    
    # Sort by delta descending
    improvers = improvers.sort_values('delta', ascending=False).head(top_n)
    
    return improvers


def get_top_decliners(df_old, df_new, metric='WPI', top_n=10):
    """
    Get employees with biggest declines
    
    Returns:
        DataFrame with top decliners (only employees in BOTH months)
    """
    comparison = get_employee_comparison(df_old, df_new, metric)
    
    # Filter to only employees who exist in BOTH months (exclude departures)
    # If new WPI is 0, they left
    comparison = comparison[comparison[f'{metric}_new'] > 0]
    
    # Filter to only declines (delta < 0)
    decliners = comparison[comparison['delta'] < 0].copy()
    
    # Sort by delta ascending (most negative first)
    decliners = decliners.sort_values('delta', ascending=True).head(top_n)
    
    return decliners


def get_top_new_employees(df_new, metric='WPI', top_n=10):
    """
    Get new employees (< 60 Days experience) with best performance
    
    Args:
        df_new: Current month DataFrame
        metric: Metric to rank by (default: 'WPI')
        top_n: Number of top performers to return
    
    Returns:
        DataFrame with top performing new hires based on experience band
    """
    # Filter to only NEW employees (< 60 Days experience)
    new_employees = df_new[df_new['threshold_tenure_days'] == '< 60 Days'].copy()
    
    # Filter to only those with actual performance (WPI > 0)
    new_employees = new_employees[new_employees[metric] > 0]
    
    # Sort by metric descending (best performers first)
    new_employees = new_employees.sort_values(metric, ascending=False).head(top_n)
    
    return new_employees


def build_shift_comparison(df_old, df_new):
    """
    Compare ticket volume by shift type

    Returns:
        DataFrame ready for plotting
    """
    old_shift = df_old.groupby('shift_type')['total_ticket_resolve_count'].sum().reset_index()
    new_shift = df_new.groupby('shift_type')['total_ticket_resolve_count'].sum().reset_index()

    old_shift = old_shift.rename(columns={'total_ticket_resolve_count': 'old_tickets'})
    new_shift = new_shift.rename(columns={'total_ticket_resolve_count': 'new_tickets'})

    merged = pd.merge(old_shift, new_shift, on='shift_type', how='outer').fillna(0)

    return merged


def build_trend_metrics(month_data: dict, month_order: list) -> pd.DataFrame:
    """
    Build KPI trend across multiple months.

    Args:
        month_data:  {month_key: DataFrame}
        month_order: List of month_keys sorted oldest  newest

    Returns:
        DataFrame with columns:
            month_key, month_label, total_tickets, avg_wpi,
            avg_engage_per_ticket, total_productive_hours,
            employee_count, avg_tickets_per_hour
    """
    rows = []
    for mk in month_order:
        df = month_data[mk]
        metrics = calculate_aggregate_metrics(df)
        rows.append({
            'month_key': mk,
            **metrics,
        })
    trend = pd.DataFrame(rows)
    return trend


def build_employee_wpi_trend(month_data: dict, month_order: list, shift_filter: str = 'Total') -> pd.DataFrame:
    """
    Build a pivoted employee  month WPI table.

    Args:
        month_data:   {month_key: DataFrame}
        month_order:  List of month_keys sorted oldest  newest
        shift_filter: 'Total' | 'Regular' | 'OT'

    Returns:
        DataFrame: rows = employees, columns = month_keys (WPI values)
    """
    frames = []
    for mk in month_order:
        df = month_data[mk].copy()

        if shift_filter == 'Regular':
            df = df[df['shift_type'] == 'REGULAR']
        elif shift_filter == 'OT':
            df = df[df['shift_type'] == 'OT']
        else:
            df = aggregate_for_total(df)

        subset = df[['empid', 'employee_name', 'WPI']].copy()
        # Carry employee_name per frame with a suffix so outer join doesn't drop names
        subset = subset.rename(columns={'WPI': mk, 'employee_name': f'_name_{mk}'})
        frames.append(subset)

    if not frames:
        return pd.DataFrame()

    # Merge all months on empid (outer join  keeps every employee)
    merged = frames[0]
    for frame in frames[1:]:
        merged = pd.merge(merged, frame, on='empid', how='outer')

    # Coalesce employee_name: take first non-null value across all month name columns
    name_cols = [f'_name_{mk}' for mk in month_order if f'_name_{mk}' in merged.columns]
    merged['employee_name'] = merged[name_cols[0]]
    for col in name_cols[1:]:
        merged['employee_name'] = merged['employee_name'].fillna(merged[col])
    merged = merged.drop(columns=name_cols)

    merged = merged.sort_values('employee_name').reset_index(drop=True)

    # Round WPI columns
    for mk in month_order:
        if mk in merged.columns:
            merged[mk] = merged[mk].round(2)

    return merged


def build_engagement_distribution_comparison(df_old, df_new, shift_filter: str = "Total"):
    """
    Build engagement bucket percentage comparison between two months.

    Returns DataFrame with columns:
        Bucket, Pct_old, Pct_new, Diff  (Diff = Pct_new - Pct_old)
    """
    def _filter(df):
        if shift_filter == "Regular":
            return df[df["shift_type"] == "REGULAR"].copy()
        elif shift_filter == "OT":
            return df[df["shift_type"] == "OT"].copy()
        return df.copy()

    old_f = _filter(df_old)
    new_f = _filter(df_new)

    avail_old = [c for c in BUCKET_COLS if c in old_f.columns]
    avail_new = [c for c in BUCKET_COLS if c in new_f.columns]

    if not avail_old and not avail_new:
        return pd.DataFrame(columns=["Bucket", "Pct_old", "Pct_new", "Diff"])

    empty_pareto = pd.DataFrame({"Bucket": [], "Percentage": []})
    old_pareto = prepare_pareto_data(old_f) if not old_f.empty else empty_pareto
    new_pareto = prepare_pareto_data(new_f) if not new_f.empty else empty_pareto

    merged = pd.merge(
        old_pareto[["Bucket", "Percentage"]].rename(columns={"Percentage": "Pct_old"}),
        new_pareto[["Bucket", "Percentage"]].rename(columns={"Percentage": "Pct_new"}),
        on="Bucket",
        how="outer",
    ).fillna(0)

    merged["Diff"] = (merged["Pct_new"] - merged["Pct_old"]).round(2)
    merged["Pct_old"] = merged["Pct_old"].round(2)
    merged["Pct_new"] = merged["Pct_new"].round(2)

    return merged

