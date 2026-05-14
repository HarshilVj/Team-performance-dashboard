import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from team_performance.dashboard.logic.capacity import prepare_capacity_view

def render_capacity(df, is_sites=False):
    st.subheader(" Capacity & Utilization")

    st.markdown(
        """
        This view shows **total hours** for each employee:
        **Engage Hours** (work time) vs **Inactive Hours** (unutilized time).
        """
    )

    cap_df = prepare_capacity_view(df, is_sites=is_sites)

    if cap_df.empty:
        st.warning("No data available after filters.")
        return

    # -------------------------------------------------
    # KPI CARDS (ABSOLUTE TOTALS)
    # -------------------------------------------------
    col1, col2, col3, col4, col5 = st.columns(5)

    total_shift_hrs = cap_df["shift_hours"].sum()
    total_engage_hrs = cap_df["engage_hours"].sum()

    col1.metric(
        "Total Engage Hours",
        round(total_engage_hrs, 2)
    )

    col2.metric(
        "Total Shift Hours",
        round(total_shift_hrs, 2)
    )

    col3.metric(
        "Total Ps Hours",
        round(cap_df["productive_hours"].sum(), 2)
    )

    col4.metric(
        "Total Productive_hours(Xs_expected)",
        round(cap_df["Productive_hours(X_Swift-old)"].sum(), 2)
    )

    col5.metric(
        "Total Productive_hours(Xs_new)",
        round(cap_df["Productive_hours(X_Swift-new)"].sum(), 2)
    )


    # -------------------------------------------------
    # PRODUCTIVE PERCENTAGE (EFFICIENCY) BY EMPLOYEE
    # -------------------------------------------------
    st.markdown("### Productive Percentage (Efficiency) by Employee    WPI")

    # Shift Type Filter
    shift_filter = st.radio(
        "Select Shift Type:",
        ["Total", "Regular", "OT"],
        horizontal=True,
        key="efficiency_shift_filter"
    )

    # Filter data based on selection
    if shift_filter == "Regular":
        filtered_cap_df = cap_df[cap_df["shift_type"] == "REGULAR"]
    elif shift_filter == "OT":
        filtered_cap_df = cap_df[cap_df["shift_type"] == "OT"]
    else:
        filtered_cap_df = cap_df

    def _calc_pp(sub_df):
        """Calculate WPI productive_percentage: Engage_Hours / Shift_Hours  100."""
        g = sub_df.groupby("employee_name")[
            ["engage_hours", "shift_hours", "attendance_days"]
        ].sum().reset_index()
        g["productive_percentage"] = (
            (g["engage_hours"] / g["shift_hours"].replace(0, float('nan'))) * 100
        ).fillna(0).replace([float('inf'), -float('inf')], 0).round(2)
        return g

    if shift_filter == "Total":
        # Aggregate all shifts per employee
        eff_df = cap_df.groupby("employee_name")[
            ["engage_hours", "shift_hours", "attendance_days"]
        ].sum().reset_index()
        eff_df["productive_percentage"] = (
            (eff_df["engage_hours"] / eff_df["shift_hours"].replace(0, float('nan'))) * 100
        ).fillna(0).replace([float('inf'), -float('inf')], 0).round(2)

    else:
        # Regular or OT: compute from the filtered subset
        eff_df = _calc_pp(filtered_cap_df)


    # Sort descending
    eff_df = eff_df.sort_values(by="productive_percentage", ascending=False)

    # -------------------------------------------------
    # 4-TIER COLOR CODING
    #   Brown  > 100%   outlier / data anomaly
    #   Green  80100%  efficient
    #   Blue   5080%   under-utilising
    #   Red    < 50%    critical under-utilising
    # -------------------------------------------------
    OUTLIER_THRESHOLD = 100  # flags and brown bars above this
    CAP_VALUE = 160           # clamped display height on chart

    # Clamp bar heights; keep real values for annotation
    eff_df["_display_pct"] = eff_df["productive_percentage"].clip(upper=CAP_VALUE)
    eff_df["_is_outlier"]  = eff_df["productive_percentage"] > OUTLIER_THRESHOLD

    def _bar_color(value):
        if value > OUTLIER_THRESHOLD:
            return "#8B4513"
        if value >= 80:
            return "#00CC96"
        if value >= 50:
            return "#636EFA"
        return "#EF553B"

    fig_eff = go.Figure()
    fig_eff.add_bar(
        x=eff_df["employee_name"],
        y=eff_df["_display_pct"],
        name="Productive Percentage",
        marker_color=[_bar_color(value) for value in eff_df["productive_percentage"]],
        text=eff_df["productive_percentage"].map(lambda value: f"{value:.1f}%"),
        textposition=[
            "inside" if value > OUTLIER_THRESHOLD else "outside"
            for value in eff_df["productive_percentage"]
        ],
        customdata=eff_df["productive_percentage"],
        hovertemplate="<b>%{x}</b><br>Productive %: <b>%{customdata:.2f}%</b><extra></extra>",
    )
    fig_eff.add_hline(
        y=100,
        line_dash="dash",
        line_color="#8B4513",
        annotation_text="100% Efficiency",
        annotation_position="top right",
    )
    if eff_df["_is_outlier"].any():
        fig_eff.add_hline(
            y=CAP_VALUE,
            line_dash="dot",
            line_color="#888888",
            annotation_text=f"Chart capped at {CAP_VALUE}%",
            annotation_position="top left",
        )
    fig_eff.update_layout(
        xaxis_title="Employee",
        yaxis_title="Productive Percentage (%)",
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=520,
        yaxis_range=[0, CAP_VALUE * 1.12],
        margin=dict(t=60, b=120, l=45, r=20),
        legend=dict(orientation="h", y=1.08),
        xaxis=dict(tickangle=-40),
    )
    st.plotly_chart(fig_eff, width="stretch", key="capacity_efficiency_chart")
    efficiency_chart = (
        eff_df[["employee_name", "productive_percentage"]]
        .rename(columns={"employee_name": "Employee", "productive_percentage": "Productive %"})
    )
    with st.expander("View productive percentage data"):
        st.dataframe(efficiency_chart, width="stretch", hide_index=True)
    if eff_df["_is_outlier"].any():
        st.caption(f"Chart values above {CAP_VALUE}% are capped; actual values remain in the tables below.")

    # -------------------------------------------------
    # COLOR LEGEND EXPLANATION
    # -------------------------------------------------
    st.markdown(
        """
        <div style="display:flex;gap:24px;font-size:13px;margin-top:-8px;margin-bottom:12px;">
            <span> &lt; 50%  Critical Under-utilising</span>
            <span> 5080%  Under-utilising</span>
            <span> 80100%  Efficient</span>
            <span> &gt; 100%  Outlier / Data anomaly</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # -------------------------------------------------
    # OUTLIER WARNING TABLE
    # -------------------------------------------------
    outliers = eff_df[eff_df["_is_outlier"]].copy()
    if not outliers.empty:
        st.warning(
            f" **{len(outliers)} employee(s) flagged as outliers** "
            f"(Productive % > {OUTLIER_THRESHOLD}%). "
            "Their bars are capped on the chart  check raw `productive_time` in the CSV for these employees."
        )
        display_cols = {
            "employee_name": "Employee",
            "productive_hours": "Engage Hrs (Total)",
            "engage_hours": "Raw Engage Src (Total)",
            "attendance_days": "Attendance Days",
            "productive_percentage": "Productive % (actual)",
        }
        outlier_display = (
            outliers[[c for c in display_cols.keys() if c in outliers.columns]]
            .rename(columns=display_cols)
            .reset_index(drop=True)
        )
        # Add a flag column
        outlier_display["Flag"] = " Outlier (>100%)"

        # Format percentage column
        pct_col = "Productive % (actual)"
        if pct_col in outlier_display.columns:
            outlier_display[pct_col] = outlier_display[pct_col].apply(lambda x: f"{float(x):.2f}%")

        st.dataframe(outlier_display, width='stretch', hide_index=True)

    # -------------------------------------------------
    # ZERO PERCENT EMPLOYEES
    # -------------------------------------------------
    zero_pct_df = eff_df[eff_df["productive_percentage"] == 0].copy()

    st.markdown("---")
    st.markdown("###  Employees with 0% Productive Percentage")

    if zero_pct_df.empty:
        st.success(" No employees with 0% productive percentage.")
    else:
        st.metric(
            label="Employees at 0% Productive %",
            value=len(zero_pct_df),
            delta=f"out of {len(eff_df)} total",
            delta_color="inverse",
        )

        zero_display_cols = {
            "employee_name":         "Employee",
            "productive_hours":      "Engage Hrs (Total)",
            "engage_hours":          "Raw Engage Src (Total)",
            "attendance_days":       "Attendance Days",
            "productive_percentage": "Productive %",
        }
        zero_display = (
            zero_pct_df[[c for c in zero_display_cols if c in zero_pct_df.columns]]
            .rename(columns=zero_display_cols)
            .reset_index(drop=True)
        )
        zero_display["Flag"] = " 0% Productive"

        st.dataframe(zero_display, width='stretch', hide_index=True)

    # -------------------------------------------------
    # Xs_Expected vs Xs_new PRODUCTIVE RATIO LINE CHART
    # -------------------------------------------------
    st.markdown("---")
    st.markdown("###  Productive Ratio Comparison  Xs_Expected vs Xs_new")

    xs_shift_filter = st.radio(
        "Select Shift Type:",
        ["Total", "Regular", "OT"],
        horizontal=True,
        key="xs_line_shift_filter"
    )

    if xs_shift_filter == "Regular":
        xs_df = cap_df[cap_df["shift_type"] == "REGULAR"]
    elif xs_shift_filter == "OT":
        xs_df = cap_df[cap_df["shift_type"] == "OT"]
    else:
        xs_df = cap_df

    # Determine the correct ticket column name for aggregation
    ticket_col = "total_ticket_resolve_count" if is_sites else "total_ticket_trip_resolve_count"
    
    # Aggregate per employee
    # We must aggregate the raw ticket count to recalculate the expected hours correctly to avoid rounding errors
    agg_cols = ["productive_hours", "engage_hours", "shift_hours"]
    if ticket_col in xs_df.columns:
        agg_cols.append(ticket_col)
        
    xs_agg = xs_df.groupby("employee_name")[agg_cols].sum().reset_index()

    # Recalculate Expected Hours
    if ticket_col in xs_agg.columns:
        xs_agg["Productive_hours(X_Swift-old)"] = (xs_agg[ticket_col] * 30 / 3600).round(2)
        xs_agg["Productive_hours(X_Swift-new)"] = (xs_agg[ticket_col] * 20 / 3600).round(2)
    else:
        xs_agg["Productive_hours(X_Swift-old)"] = 0.0
        xs_agg["Productive_hours(X_Swift-new)"] = 0.0

    # ---- Ratio thresholds ----
    RATIO_CAP       = 1.5   # display cap  anything above is clamped here
    RATIO_HIGH_OUT  = 1.0   # > 1.0   high outlier
    RATIO_OK_HIGH   = 1.0   # upper bound of "okay" band
    RATIO_OK_LOW    = 0.8   # lower bound of "okay" band
    RATIO_LOW_OUT   = 0.5   # < 0.5   low outlier

    # Productive Ratio = Xs_hours / engage_hours  (raw, uncapped)
    xs_agg["Xs_expected_Ratio_raw"] = (
        xs_agg["Productive_hours(X_Swift-old)"] / xs_agg["engage_hours"].replace(0, float('nan'))
    ).fillna(0).round(4)

    xs_agg["Xs_new_Ratio_raw"] = (
        xs_agg["Productive_hours(X_Swift-new)"] / xs_agg["engage_hours"].replace(0, float('nan'))
    ).fillna(0).round(4)

    # Capped versions for display
    xs_agg["Xs_expected_Ratio"] = xs_agg["Xs_expected_Ratio_raw"].clip(upper=RATIO_CAP).round(4)
    xs_agg["Xs_new_Ratio"]      = xs_agg["Xs_new_Ratio_raw"].clip(upper=RATIO_CAP).round(4)

    # Productive % (WPI) = Engage Hours / Shift Hours  scaled to ratio (divide by 100)
    xs_agg["WPI_ratio"] = (
        xs_agg["engage_hours"] / xs_agg["shift_hours"].replace(0, float('nan'))
    ).fillna(0).round(4)

    # Outlier flags (based on raw ratio)
    xs_agg["_exp_high_outlier"] = xs_agg["Xs_expected_Ratio_raw"] > RATIO_HIGH_OUT
    xs_agg["_exp_low_outlier"]  = xs_agg["Xs_expected_Ratio_raw"] < RATIO_LOW_OUT
    xs_agg["_exp_okay"]         = (xs_agg["Xs_expected_Ratio_raw"] >= RATIO_OK_LOW) & (xs_agg["Xs_expected_Ratio_raw"] <= RATIO_OK_HIGH)
    xs_agg["_new_high_outlier"] = xs_agg["Xs_new_Ratio_raw"] > RATIO_HIGH_OUT
    xs_agg["_new_low_outlier"]  = xs_agg["Xs_new_Ratio_raw"] < RATIO_LOW_OUT
    xs_agg["_new_okay"]         = (xs_agg["Xs_new_Ratio_raw"] >= RATIO_OK_LOW) & (xs_agg["Xs_new_Ratio_raw"] <= RATIO_OK_HIGH)

    xs_agg = xs_agg.sort_values("Xs_expected_Ratio", ascending=False)

    def _ratio_color(value):
        if value > RATIO_HIGH_OUT:
            return "#8B4513"
        if value < RATIO_LOW_OUT:
            return "#EF553B"
        if RATIO_OK_LOW <= value <= RATIO_OK_HIGH:
            return "#00CC96"
        return "#636EFA"

    fig_xs = go.Figure()
    fig_xs.add_scatter(
        x=xs_agg["employee_name"],
        y=xs_agg["Xs_expected_Ratio"],
        mode="lines+markers",
        name="Xs_Expected Ratio",
        line=dict(color="#FFA15A", width=2),
        marker=dict(
            size=8,
            color=[_ratio_color(value) for value in xs_agg["Xs_expected_Ratio_raw"]],
            line=dict(width=1, color="white"),
        ),
        customdata=xs_agg["Xs_expected_Ratio_raw"],
        hovertemplate="<b>%{x}</b><br>Xs_Expected Ratio: <b>%{customdata:.4f}</b><extra></extra>",
    )
    fig_xs.add_scatter(
        x=xs_agg["employee_name"],
        y=xs_agg["Xs_new_Ratio"],
        mode="lines+markers",
        name="Xs_new Ratio",
        line=dict(color="#00CC96", width=2),
        marker=dict(
            size=8,
            color=[_ratio_color(value) for value in xs_agg["Xs_new_Ratio_raw"]],
            line=dict(width=1, color="white"),
        ),
        customdata=xs_agg["Xs_new_Ratio_raw"],
        hovertemplate="<b>%{x}</b><br>Xs_new Ratio: <b>%{customdata:.4f}</b><extra></extra>",
    )
    fig_xs.add_scatter(
        x=xs_agg["employee_name"],
        y=xs_agg["WPI_ratio"],
        mode="lines+markers",
        name="Productive % WPI (/100)",
        line=dict(color="#636EFA", width=2, dash="dot"),
        marker=dict(size=6, symbol="diamond"),
    )
    if (
        (xs_agg["Xs_expected_Ratio_raw"] > RATIO_CAP).any()
        or (xs_agg["Xs_new_Ratio_raw"] > RATIO_CAP).any()
    ):
        fig_xs.add_hline(
            y=RATIO_CAP,
            line_dash="dot",
            line_color="#888888",
            annotation_text=f"Values capped at {RATIO_CAP}",
            annotation_position="top right",
        )
    fig_xs.add_hline(y=RATIO_HIGH_OUT, line_dash="dash", line_color="#8B4513", annotation_text="> 1.0 High Outlier")
    fig_xs.add_hline(y=RATIO_OK_LOW, line_dash="dash", line_color="#00CC96", annotation_text="0.8 Okay lower bound")
    fig_xs.add_hline(y=RATIO_LOW_OUT, line_dash="dash", line_color="#EF553B", annotation_text="< 0.5 Low Outlier")
    fig_xs.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis_title="Employee",
        yaxis_title="Ratio",
        height=480,
        yaxis_range=[0, RATIO_CAP * 1.12],
        legend=dict(orientation="h", y=1.10),
        margin=dict(t=60, b=120, l=45, r=20),
        xaxis=dict(tickangle=-45),
    )
    st.plotly_chart(fig_xs, width="stretch", key="capacity_xs_ratio_chart")
    ratio_chart = xs_agg[
        ["employee_name", "Xs_expected_Ratio_raw", "Xs_new_Ratio_raw", "WPI_ratio"]
    ].rename(
        columns={
            "employee_name": "Employee",
            "Xs_expected_Ratio_raw": "Xs_Expected Ratio",
            "Xs_new_Ratio_raw": "Xs_new Ratio",
            "WPI_ratio": "Productive % WPI (/100)",
        }
    )
    with st.expander("View productive ratio data"):
        st.dataframe(ratio_chart, width="stretch", hide_index=True)
    if (
        (xs_agg["Xs_expected_Ratio_raw"] > RATIO_CAP).any()
        or (xs_agg["Xs_new_Ratio_raw"] > RATIO_CAP).any()
    ):
        st.caption(f"Ratio values above {RATIO_CAP} are capped; actual values remain in the outlier tables below.")
    st.markdown(
        """
        <div style="display:flex;gap:24px;font-size:13px;margin-top:-8px;margin-bottom:12px;">
            <span> &lt; 0.5  Low Outlier</span>
            <span> 0.50.8  Below Okay</span>
            <span> 0.81.0  Okay</span>
            <span> &gt; 1.0  High Outlier (capped at 1.5)</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Determine the correct ticket column name
    ticket_col = "total_ticket_resolve_count" if is_sites else "total_ticket_trip_resolve_count"
    
    # --- Outlier warning tables ---
    exp_display_cols = {
        "employee_name": "Employee", 
        "Xs_expected_Ratio_raw": "Xs_Expected Ratio (actual)",
        "Productive_hours(X_Swift-old)": "Expected Productive Hours",
        "productive_hours": "PS Hours (Actual)",
        "engage_hours": "Engage Hours",
        "shift_hours": "Total Shift Hours"
    }
    new_display_cols = {
        "employee_name": "Employee", 
        "Xs_new_Ratio_raw": "Xs_new Ratio (actual)",
        "Productive_hours(X_Swift-new)": "Expected Productive Hours",
        "productive_hours": "PS Hours (Actual)",
        "engage_hours": "Engage Hours",
        ticket_col: "Unique Trip Count" if not is_sites else "Action Count",
        "shift_hours": "Total Shift Hours"
    }

    high_outliers_exp = xs_agg[xs_agg["_exp_high_outlier"]].rename(columns=exp_display_cols)
    high_outliers_exp = high_outliers_exp[[c for c in exp_display_cols.values() if c in high_outliers_exp.columns]]

    high_outliers_new = xs_agg[xs_agg["_new_high_outlier"]].rename(columns=new_display_cols)
    high_outliers_new = high_outliers_new[[c for c in new_display_cols.values() if c in high_outliers_new.columns]]

    low_outliers_exp = xs_agg[xs_agg["_exp_low_outlier"]].rename(columns=exp_display_cols)
    low_outliers_exp = low_outliers_exp[[c for c in exp_display_cols.values() if c in low_outliers_exp.columns]]

    low_outliers_new = xs_agg[xs_agg["_new_low_outlier"]].rename(columns=new_display_cols)
    low_outliers_new = low_outliers_new[[c for c in new_display_cols.values() if c in low_outliers_new.columns]]

    okay_exp = xs_agg[xs_agg["_exp_okay"]].rename(columns=exp_display_cols)
    okay_exp = okay_exp[[c for c in exp_display_cols.values() if c in okay_exp.columns]]

    okay_new = xs_agg[xs_agg["_new_okay"]].rename(columns=new_display_cols)
    okay_new = okay_new[[c for c in new_display_cols.values() if c in okay_new.columns]]

    if not high_outliers_exp.empty or not high_outliers_new.empty:
        st.warning(
            f" **High Outliers (Ratio > 1.0):** "
            f"{len(high_outliers_exp)} in Xs_Expected, {len(high_outliers_new)} in Xs_new. "
            "Bars are capped at 1.5 on the chart."
        )
        hcol1, hcol2 = st.columns(2)
        if not high_outliers_exp.empty:
            hcol1.markdown("**Xs_Expected  High Outliers**")
            hcol1.dataframe(high_outliers_exp.reset_index(drop=True), width='stretch', hide_index=True)
        if not high_outliers_new.empty:
            hcol2.markdown("**Xs_new  High Outliers**")
            hcol2.dataframe(high_outliers_new.reset_index(drop=True), width='stretch', hide_index=True)

    if not low_outliers_exp.empty or not low_outliers_new.empty:
        st.error(
            f" **Low Outliers (Ratio < 0.5):** "
            f"{len(low_outliers_exp)} in Xs_Expected, {len(low_outliers_new)} in Xs_new."
        )
        lcol1, lcol2 = st.columns(2)
        if not low_outliers_exp.empty:
            lcol1.markdown("**Xs_Expected  Low Outliers**")
            lcol1.dataframe(low_outliers_exp.reset_index(drop=True), width='stretch', hide_index=True)
        if not low_outliers_new.empty:
            lcol2.markdown("**Xs_new  Low Outliers**")
            lcol2.dataframe(low_outliers_new.reset_index(drop=True), width='stretch', hide_index=True)

    if not okay_exp.empty or not okay_new.empty:
        st.success(
            f" **Okay Band (Ratio 0.81.0):** "
            f"{len(okay_exp)} in Xs_Expected, {len(okay_new)} in Xs_new."
        )
        ocol1, ocol2 = st.columns(2)
        if not okay_exp.empty:
            ocol1.markdown("**Xs_Expected  Okay Band**")
            ocol1.dataframe(okay_exp.reset_index(drop=True), width='stretch', hide_index=True)
        if not okay_new.empty:
            ocol2.markdown("**Xs_new  Okay Band**")
            ocol2.dataframe(okay_new.reset_index(drop=True), width='stretch', hide_index=True)

    # -------------------------------------------------
    # DETAIL TABLE (SHOWS BREAKDOWNS INCLUDING PER DAY)
    # -------------------------------------------------
    with st.expander(" View Capacity Details"):
        # Create a deep copy for transformation
        df_display = cap_df.copy()

        # Calculate metrics for Xs_expected
        df_display["Xs_expected_Hours"] = df_display["Productive_hours(X_Swift-old)"]
        df_display["Xs_expected_Ratio"] = (df_display["Productive_hours(X_Swift-old)"] / df_display["engage_hours"].replace(0, float('nan'))).fillna(0).round(2)
        df_display["Xs_expected_Pct"]   = ((df_display["Productive_hours(X_Swift-old)"] / df_display["shift_hours"].replace(0, float('nan'))) * 100).fillna(0).round(2)

        # Calculate metrics for Xs_new
        df_display["Xs_new_Hours"] = df_display["Productive_hours(X_Swift-new)"]
        df_display["Xs_new_Ratio"] = (df_display["Productive_hours(X_Swift-new)"] / df_display["engage_hours"].replace(0, float('nan'))).fillna(0).round(2)
        df_display["Xs_new_Pct"]   = ((df_display["Productive_hours(X_Swift-new)"] / df_display["shift_hours"].replace(0, float('nan'))) * 100).fillna(0).round(2)

        # Select and order columns
        # Base columns + The new grouped metrics
        base_cols = ["employee_name", "shift_type", "attendance_days", "productive_hours", "shift_hours", "engage_hours"]
        
        # Rename base columns for cleaner look
        df_display = df_display.rename(columns={
            "employee_name": "Employee",
            "shift_type": "Shift Type",
            "attendance_days": "Attendance Days",
            "productive_hours": "Ps Hours",
            "shift_hours": "Total Shift Hours",
            "engage_hours": "Engage Hours"
        })
        # Calculate WPI Productive Percentage: Engage / Shift  100
        df_display["Productive_percentage_WPI"] = (
            (df_display["Engage Hours"] / df_display["Total Shift Hours"].replace(0, float('nan'))) * 100
        ).fillna(0).round(2)

        final_cols = [
                "Employee", "Shift Type", "Attendance Days", "Ps Hours", "Total Shift Hours",
            "Engage Hours", "Productive_percentage_WPI",
            "Xs_expected_Hours", "Xs_expected_Ratio", "Xs_expected_Pct",
            "Xs_new_Hours", "Xs_new_Ratio", "Xs_new_Pct"
        ]
        
        df_final = df_display[[c for c in final_cols if c in df_display.columns]]

        # Create MultiIndex for hierarchical headers
        # Columns 0-5 are "Base Info"
        # Columns 6-8 are "Xs_expected"
        # Columns 9-11 are "Xs_new"
        columns = [
            ("", "Employee"), ("", "Shift Type"), ("", "Attendance Days"), 
            ("", "Ps Hours"), ("", "Total Shift Hours"), ("", "Engage Hours"),
            ("", "Productive_percentage(WPI)"),
            ("Xs_expected", "Productive Hours"), ("Xs_expected", "Productive Ratio"), ("Xs_expected", "Productive %"),
            ("Xs_new", "Productive Hours"), ("Xs_new", "Productive Ratio"), ("Xs_new", "Productive %")
        ]
        df_final.columns = pd.MultiIndex.from_tuples(columns)

        st.dataframe(df_final, width='stretch', hide_index=True)

