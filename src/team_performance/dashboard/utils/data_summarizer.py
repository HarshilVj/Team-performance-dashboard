import pandas as pd

def summarize_metrics(df: pd.DataFrame, is_sites: bool = False) -> str:
    """
    Extracts high-level aggregated numbers from the dashboard DataFrame without
    exposing raw, row-by-row sensitive data.
    """
    if df.empty:
        return "No data available in the current selection."
        
    # Robust column mapping
    cols = {c.lower(): c for c in df.columns}
    emp_col = cols.get("employee_name", "employee_name")
    resolve_col = cols.get("total_ticket_resolve_count", "total_ticket_resolve_count")
    
    if emp_col not in df.columns:
        return f"Error: Employee identity column not found in data. (Columns: {list(df.columns[:5])})"

    # Calculate overall metrics
    total_tickets = df[resolve_col].sum() if resolve_col in df.columns else 0
    avg_engage = df["engage_per_ticket"].mean() if "engage_per_ticket" in df.columns else 0.0
    
    summary_lines = []
    
    # Context
    summary_lines.append(f"- Total Employees in Filter: {len(df[emp_col].unique())}")
    summary_lines.append(f"- Total Ticket Actions: {int(total_tickets):,}")
    summary_lines.append(f"- Average Engagement Time per Action: {avg_engage:.2f} seconds")
    
    # WPI Context (if available)
    if "WPI" in df.columns:
        avg_wpi = df["WPI"].mean()
        summary_lines.append(f"- Average Work Performance Index (WPI): {avg_wpi:.2f}")
    
    # Shift Distribution
    if "shift_type" in df.columns and resolve_col in df.columns:
        shift_counts = df.groupby("shift_type")[resolve_col].sum().to_dict()
        summary_lines.append(f"- Shift Ticket Distribution: {shift_counts}")

    # --- Engagement Distribution & Threshold Logic ---
    from team_performance.dashboard.logic.threshold_70 import BUCKET_COLS
    from team_performance.dashboard.logic.threshold_70_trip import TRIP_BUCKET_COLS

    def get_bucket_at_threshold(df, cols, target):
        total = df[cols].sum().sum()
        if total == 0: return "N/A"
        cum = 0
        for c in cols:
            cum += df[c].sum()
            if (cum / total) * 100 >= target:
                return c.replace('engage_trip_', '').replace('engage_', '').replace('_', ' ').title()
        return "N/A"

    # Actions 40% and 70%
    action_40 = get_bucket_at_threshold(df, BUCKET_COLS, 40)
    action_70 = get_bucket_at_threshold(df, BUCKET_COLS, 70)
    
    # Trips 40% and 70%
    trip_40 = get_bucket_at_threshold(df, TRIP_BUCKET_COLS, 40)
    trip_70 = get_bucket_at_threshold(df, TRIP_BUCKET_COLS, 70)

    summary_lines.append("\n### Engagement Distribution (Work Completion)")
    summary_lines.append(f"- **Actions Distribution**:")
    summary_lines.append(f"  - 40% Work Completed by: {action_40}")
    summary_lines.append(f"  - 70% Work Completed by: {action_70}")
    
    summary_lines.append(f"- **Trips Distribution**:")
    summary_lines.append(f"  - 40% Work Completed by: {trip_40}")
    summary_lines.append(f"  - 70% Work Completed by: {trip_70}")

    # Top/Bottom Performers logic... (rest of the code)
    if "WPI" in df.columns and resolve_col in df.columns:
        # Sort by WPI for top performers
        top_df = df.groupby(emp_col, as_index=False)[["WPI", resolve_col]].mean()
        top_df = top_df.sort_values(by="WPI", ascending=False)
        
        # Get top 3
        top_3 = top_df.head(3)
        top_str = ", ".join([f"{row[emp_col]} (WPI: {row['WPI']:.2f}, Tickets: {row[resolve_col]:.0f})" for _, row in top_3.iterrows()])
        summary_lines.append(f"- Top 3 Performers by WPI: {top_str}")

        # Get bottom 3
        bottom_3 = top_df.tail(3)
        bottom_str = ", ".join([f"{row[emp_col]} (WPI: {row['WPI']:.2f}, Tickets: {row[resolve_col]:.0f})" for _, row in bottom_3.iterrows()])
        summary_lines.append(f"- Bottom 3 Performers by WPI (Needs Attention): {bottom_str}")

    # --- Capacity Output (Xs Ratios) ---
    if "shift_timing_sec" in df.columns and "engage_time_seconds" in df.columns:
        # We need the appropriate ticket column for calculating productive hours
        ticket_col = "total_ticket_trip_resolve_count" if "total_ticket_trip_resolve_count" in df.columns else "total_ticket_resolve_count"
        
        if ticket_col in df.columns:
            # Aggregate by employee to calculate ratios
            agg_df = df.groupby(emp_col, as_index=False)[["shift_timing_sec", "engage_time_seconds", ticket_col]].sum()
            agg_df["engage_hours"] = (agg_df["engage_time_seconds"] / 3600).fillna(0)
            
            # Reconstruct the capacity calculation logic
            agg_df["Xs_expected_Hours"] = (agg_df[ticket_col] * 30 / 3600).fillna(0)
            agg_df["Xs_new_Hours"] = (agg_df[ticket_col] * 20 / 3600).fillna(0)
            
            # Ratios
            agg_df["Xs_expected_Ratio"] = (agg_df["Xs_expected_Hours"] / agg_df["engage_hours"].replace(0, float('nan'))).fillna(0)
            agg_df["Xs_new_Ratio"] = (agg_df["Xs_new_Hours"] / agg_df["engage_hours"].replace(0, float('nan'))).fillna(0)
            
            # Find High Outliers (> 1.0)
            high_exp = agg_df[agg_df["Xs_expected_Ratio"] > 1.0]
            high_new = agg_df[agg_df["Xs_new_Ratio"] > 1.0]
            
            summary_lines.append(f"\n### Capacity & Utilization Outliers")
            summary_lines.append(f"- An 'Outlier' is defined as an employee where their expected productive hours (based on standard time per task) is greater than their actual logged engage hours. This gap indicates a potential issue.")
            
            if not high_exp.empty:
                # Format: Name (Ratio: 1.25)
                outliers_str = ", ".join([f"{row[emp_col]} (Ratio: {row['Xs_expected_Ratio']:.2f})" for _, row in high_exp.iterrows()])
                summary_lines.append(f"- High Outliers for Xs_Expected (Old benchmark > 1.0): {outliers_str}")
            else:
                summary_lines.append("- No High Outliers for Xs_Expected.")
                
            if not high_new.empty:
                outliers_str = ", ".join([f"{row[emp_col]} (Ratio: {row['Xs_new_Ratio']:.2f})" for _, row in high_new.iterrows()])
                summary_lines.append(f"- High Outliers for Xs_new (New benchmark > 1.0): {outliers_str}")
            else:
                summary_lines.append("- No High Outliers for Xs_new.")

    return "\n".join(summary_lines)

