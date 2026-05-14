"""
Monthly comparison view.

This view intentionally uses native Streamlit charts and plain dataframes.
That keeps the page stable when older months include employees that are
missing in newer months, which creates nulls in comparison tables.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots

KPI_COLORS = {
    'total_tickets':          '#636EFA',  # Blue
    'avg_wpi':                '#00CC96',  # Green
    'avg_engage_per_ticket':  '#FFA15A',  # Orange
    'total_productive_hours': '#EF553B',  # Red
}

from team_performance.dashboard.logic.comparison import (
    aggregate_for_total,
    build_employee_wpi_trend,
    build_engagement_distribution_comparison,
    build_shift_comparison,
    build_trend_metrics,
    compare_months,
    get_employee_comparison,
    get_top_decliners,
    get_top_improvers,
    get_top_new_employees,
    load_multiple_months,
)
from team_performance.dashboard.utils.file_utils import (
    format_month_display,
    get_available_data_files,
    parse_month_for_sorting,
)


def render_comparison(current_month_key, current_team="Team (VSC, Stamping)"):
    is_sites = "Sites" in current_team
    st.subheader("Monthly Comparison Analysis")
    st.caption("Compare performance metrics across months.")

    available_files = get_available_data_files(team=current_team)
    if len(available_files) < 2:
        st.warning("Need at least 2 months of data for comparison.")
        return

    month_options = {item["display_name"]: item["month_key"] for item in available_files}
    display_names = list(month_options.keys())

    selected_displays = st.multiselect(
        "Select months to compare",
        options=display_names,
        default=display_names[:2],
        key="comp_month_range_v2",
    )

    if len(selected_displays) < 2:
        st.info("Please select at least 2 months.")
        return

    selected_keys = [month_options[name] for name in selected_displays if name in month_options]
    selected_keys = sorted(selected_keys, key=parse_month_for_sorting)
    selected_labels = [format_month_display(month_key) for month_key in selected_keys]

    with st.spinner("Loading comparison data"):
        month_data = load_multiple_months(tuple(selected_keys), team=current_team)

    shift_filter = st.radio(
        "Select Shift Type:",
        ["Total", "Regular", "OT"],
        horizontal=True,
        key="wpi_comparison_shift_filter",
    )

    def apply_shift(df: pd.DataFrame) -> pd.DataFrame:
        if shift_filter == "Regular":
            return df[df["shift_type"] == "REGULAR"].copy()
        if shift_filter == "OT":
            return df[df["shift_type"] == "OT"].copy()
        return aggregate_for_total(df)

    if len(selected_keys) == 2:
        _render_two_month_comparison(
            month_data=month_data,
            selected_keys=selected_keys,
            selected_labels=selected_labels,
            shift_filter=shift_filter,
            apply_shift=apply_shift,
            is_sites=is_sites,
        )
    else:
        _render_multi_month_comparison(
            month_data=month_data,
            selected_keys=selected_keys,
            selected_labels=selected_labels,
            shift_filter=shift_filter,
            apply_shift=apply_shift,
        )


def _render_two_month_comparison(
    month_data: dict[str, pd.DataFrame],
    selected_keys: list[str],
    selected_labels: list[str],
    shift_filter: str,
    apply_shift,
    is_sites: bool,
) -> None:
    old_key, new_key = selected_keys
    old_label, new_label = selected_labels
    old_df = month_data[old_key]
    new_df = month_data[new_key]

    old_filtered = apply_shift(old_df)
    new_filtered = apply_shift(new_df)
    comparisons = compare_months(old_filtered, new_filtered)

    st.markdown("### Overall Performance Metrics")
    first_row = st.columns(4)
    _metric(first_row[0], "Total Tickets", comparisons["total_tickets"], "{:,.0f}")
    _metric(first_row[1], "Avg WPI", comparisons["avg_wpi"], "{:.2f}")
    label = "Avg Engage/Site (sec)" if is_sites else "Avg Engage/Ticket (sec)"
    _metric(first_row[2], label, comparisons["avg_engage_per_ticket"], "{:.2f}", delta_color="inverse")
    _metric(first_row[3], "Productive % (WPI)", comparisons["total_productive_hours"], "{:.2f}%")

    second_row = st.columns(4)
    _metric(second_row[0], "Employee Count", comparisons["employee_count"], "{:,.0f}")
    _metric(second_row[1], "Top Performers", comparisons["top_performers"], "{:,.0f}")
    _metric(second_row[2], "Needs Attention", comparisons["needs_attention"], "{:,.0f}", delta_color="inverse")
    _metric(second_row[3], "Total Engage Hours", comparisons["total_engage_hours"], "{:,.2f}")

    st.divider()
    st.markdown("### Engagement Distribution")
    eng_dist = build_engagement_distribution_comparison(old_df, new_df, shift_filter=shift_filter)
    if eng_dist.empty:
        st.info("No engagement bucket data available for these months.")
    else:
        fig_eng = make_subplots(
            rows=2, cols=1,
            row_heights=[0.62, 0.38],
            vertical_spacing=0.12,
            subplot_titles=[
                f"Distribution % by Bucket — {old_label} vs {new_label}",
                f"Change (%) — {new_label} minus {old_label}  ·  (+) = more tickets, (−) = fewer",
            ],
        )

        fig_eng.add_bar(
            row=1, col=1,
            x=eng_dist["Bucket"], y=eng_dist["Pct_old"],
            name=old_label, marker_color="#636EFA",
            text=eng_dist["Pct_old"].apply(lambda v: f"{v:.1f}%"),
            textposition="outside", textfont=dict(size=10),
            hovertemplate="%{x}<br>" + old_label + ": %{y:.1f}%<extra></extra>",
        )
        fig_eng.add_bar(
            row=1, col=1,
            x=eng_dist["Bucket"], y=eng_dist["Pct_new"],
            name=new_label, marker_color="#00CC96",
            text=eng_dist["Pct_new"].apply(lambda v: f"{v:.1f}%"),
            textposition="outside", textfont=dict(size=10),
            hovertemplate="%{x}<br>" + new_label + ": %{y:.1f}%<extra></extra>",
        )

        diff_colors = ["#00CC96" if d >= 0 else "#EF553B" for d in eng_dist["Diff"]]
        diff_text = eng_dist["Diff"].apply(lambda d: f"+{d:.1f}%" if d >= 0 else f"{d:.1f}%")
        fig_eng.add_bar(
            row=2, col=1,
            x=eng_dist["Bucket"], y=eng_dist["Diff"],
            name="Change (pp)", marker_color=diff_colors,
            text=diff_text, textposition="outside", textfont=dict(size=10),
            hovertemplate="%{x}<br>Change: %{y:+.1f} pp<extra></extra>",
        )
        fig_eng.add_hline(y=0, row=2, col=1, line_color="white", line_width=1, opacity=0.4)

        fig_eng.update_layout(
            barmode="group", template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            height=700, legend=dict(orientation="h", y=1.04),
            margin=dict(t=60, b=40, l=40, r=20),
        )
        fig_eng.update_yaxes(title_text="% of Tickets", row=1, col=1)
        fig_eng.update_yaxes(title_text="Difference (pp)", row=2, col=1)
        fig_eng.update_xaxes(tickangle=-30, title_text="Engagement Duration Bucket", row=2, col=1)

        st.plotly_chart(fig_eng, width="stretch", key="eng_dist_pareto")
        
        with st.expander("View engagement distribution data"):
            _show_table(eng_dist)

        top_grow = eng_dist.loc[eng_dist["Diff"].idxmax()]
        top_shrink = eng_dist.loc[eng_dist["Diff"].idxmin()]
        col1, col2 = st.columns(2)
        col1.success(
            f"Biggest Increase: {top_grow['Bucket']} grew by "
            f"{top_grow['Diff']:+.1f} pp"
        )
        col2.error(
            f"Biggest Decrease: {top_shrink['Bucket']} changed by "
            f"{top_shrink['Diff']:+.1f} pp"
        )

    st.divider()
    st.markdown("### Ticket Volume by Shift Type")
    shift_comp = build_shift_comparison(old_df, new_df)
    
    fig_shift = go.Figure()
    fig_shift.add_bar(x=shift_comp['shift_type'], y=shift_comp['old_tickets'],
                      name=old_label, marker_color='#636EFA')
    fig_shift.add_bar(x=shift_comp['shift_type'], y=shift_comp['new_tickets'],
                      name=new_label, marker_color='#00CC96')
    fig_shift.update_layout(barmode='group', xaxis_title="Shift Type",
                            yaxis_title="Total Tickets",
                            template="plotly_dark",
                            paper_bgcolor='rgba(0,0,0,0)',
                            plot_bgcolor='rgba(0,0,0,0)',
                            height=400,
                            legend=dict(orientation="h", y=1.1))
    st.plotly_chart(fig_shift, width='stretch')

    with st.expander("View shift volume data"):
        _show_table(shift_comp.rename(columns={"shift_type": "Shift Type"}))

    st.divider()
    st.markdown("### WPI Top Improvers & Decliners")
    col1, col2 = st.columns(2)
    with col1:
        st.markdown("#### Top Improvers")
        improvers = get_top_improvers(old_filtered, new_filtered, metric="WPI", top_n=10)
        _show_table(_employee_delta_table(improvers), empty_message="No improvements found.")
    with col2:
        st.markdown("#### Top Decliners")
        decliners = get_top_decliners(old_filtered, new_filtered, metric="WPI", top_n=10)
        _show_table(_employee_delta_table(decliners), empty_message="No declines found.")

    st.divider()
    st.markdown("### Top Performing New Employees")
    new_employees = get_top_new_employees(new_df, metric="WPI", top_n=10)
    if new_employees.empty:
        st.info(f"No employees with < 60 Days experience found in {new_label}.")
    else:
        table = new_employees[
            ["employee_name", "WPI", "total_ticket_resolve_count", "engage_per_ticket", "shift_type"]
        ].rename(
            columns={
                "employee_name": "Employee",
                "WPI": "WPI Score",
                "total_ticket_resolve_count": "Total Tickets",
                "engage_per_ticket": "Avg Engage/Ticket (sec)",
                "shift_type": "Shift Type",
            }
        )
        _show_table(table)

    with st.expander("Full Employee-Level Comparison"):
        full_comparison = get_employee_comparison(old_filtered, new_filtered, metric="WPI")
        _show_table(_employee_delta_table(full_comparison), empty_message="No comparison rows available.")

def _render_multi_month_comparison(
    month_data: dict[str, pd.DataFrame],
    selected_keys: list[str],
    selected_labels: list[str],
    shift_filter: str,
    apply_shift,
) -> None:
    st.markdown(f"### Trend Analysis: {' -> '.join(selected_labels)}")

    filtered_month_data = {month_key: apply_shift(month_data[month_key]) for month_key in selected_keys}
    trend_df = build_trend_metrics(filtered_month_data, selected_keys)
    trend_df["Month"] = selected_labels

    st.markdown("#### Key Metrics Over Time")
    metric_columns = {
        "total_tickets": ("Total Tickets", KPI_COLORS['total_tickets']),
        "avg_wpi": ("Average WPI", KPI_COLORS['avg_wpi']),
        "avg_engage_per_ticket": ("Avg Engage/Ticket (sec)", KPI_COLORS['avg_engage_per_ticket']),
        "total_productive_hours": ("Productive % (WPI)", KPI_COLORS['total_productive_hours']),
    }

    row1 = st.columns(2)
    row2 = st.columns(2)
    for idx, (column, (label, color)) in enumerate(metric_columns.items()):
        target = row1[idx] if idx < 2 else row2[idx - 2]
        with target:
            st.caption(label)
            fig = go.Figure()
            fig.add_scatter(
                x=trend_df['Month'],
                y=trend_df[column],
                mode='lines+markers+text',
                name=label,
                line=dict(color=color, width=3),
                marker=dict(size=9),
                text=trend_df[column].apply(
                    lambda v: f"{v:,.0f}" if v >= 100 else f"{v:.2f}"
                ),
                textposition='top center',
                textfont=dict(size=11, color='white'),
            )
            fig.update_layout(
                title=dict(text=label, font=dict(size=14)),
                template='plotly_dark',
                paper_bgcolor='rgba(0,0,0,0)',
                plot_bgcolor='rgba(0,0,0,0)',
                height=280,
                margin=dict(t=45, b=30, l=40, r=20),
                showlegend=False,
                xaxis=dict(tickangle=-20),
            )
            st.plotly_chart(fig, width='stretch', key=f"trend_{column}")

            with st.expander(f"View {label} data"):
                chart_data = trend_df[["Month", column]].rename(columns={column: label})
                _show_table(chart_data)

    st.divider()
    st.markdown("#### Normalised Trend")
    
    fig_all = go.Figure()
    for column, (label, color) in metric_columns.items():
        series = trend_df[column].astype(float)
        minimum = series.min()
        maximum = series.max()
        normalised = ((series - minimum) / (maximum - minimum) * 100) if maximum != minimum else (series * 0 + 50)
        
        fig_all.add_scatter(
            x=trend_df['Month'],
            y=normalised,
            mode='lines+markers',
            name=label,
            line=dict(color=color, width=2),
            marker=dict(size=8),
        )

    fig_all.update_layout(
        template='plotly_dark',
        paper_bgcolor='rgba(0,0,0,0)',
        plot_bgcolor='rgba(0,0,0,0)',
        height=360,
        yaxis_title='Normalised Score (0–100)',
        legend=dict(orientation='h', y=1.12),
        margin=dict(t=40, b=30),
    )
    st.plotly_chart(fig_all, width='stretch', key="trend_normalised")

    with st.expander("View normalised trend data"):
        norm_table = pd.DataFrame({"Month": trend_df["Month"]})
        for c, (l, _) in metric_columns.items():
            series = trend_df[c].astype(float)
            minimum = series.min()
            maximum = series.max()
            norm_table[l] = ((series - minimum) / (maximum - minimum) * 100) if maximum != minimum else 50.0
        _show_table(norm_table)

    st.divider()
    st.markdown("#### Employee WPI Across Selected Months")
    wpi_trend = build_employee_wpi_trend(month_data, selected_keys, shift_filter=shift_filter)
    if wpi_trend.empty:
        st.info("No employee WPI data available for the selected months and shift type.")
        return

    rename_map = dict(zip(selected_keys, selected_labels))
    wpi_display = wpi_trend.rename(columns=rename_map)
    first_month = selected_labels[0]
    last_month = selected_labels[-1]
    wpi_display["Trend"] = wpi_display.apply(
        lambda row: _trend_label(row.get(first_month), row.get(last_month)),
        axis=1,
    )
    keep_cols = ["employee_name", *selected_labels, "Trend"]
    wpi_display = wpi_display[[column for column in keep_cols if column in wpi_display.columns]]
    wpi_display = wpi_display.rename(columns={"employee_name": "Employee"})
    _show_table(wpi_display)


def _metric(column, label: str, comp: dict, value_format: str, delta_color: str = "normal") -> None:
    value = _format_value(comp["new"], value_format)
    delta = f"{_format_signed(comp['delta'])} ({float(comp['percent']):+.1f}%)"
    column.metric(label, value, delta=delta, delta_color=delta_color)


def _format_value(value, fmt: str) -> str:
    try:
        return fmt.format(float(value))
    except Exception:
        return str(value)


def _format_signed(value) -> str:
    try:
        return f"{float(value):+,.2f}"
    except Exception:
        return str(value)


def _employee_delta_table(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    columns = ["employee_name", "WPI_old", "WPI_new", "delta", "percent_change"]
    existing = [column for column in columns if column in df.columns]
    table = df[existing].copy()
    return table.rename(
        columns={
            "employee_name": "Employee",
            "WPI_old": "Previous WPI",
            "WPI_new": "Current WPI",
            "delta": "Change",
            "percent_change": "% Change",
        }
    )


def _show_table(df: pd.DataFrame, empty_message: str = "No rows available.") -> None:
    if df.empty:
        st.info(empty_message)
        return
    st.dataframe(_format_numeric_table(df), width="stretch", hide_index=True)


def _format_numeric_table(df: pd.DataFrame) -> pd.DataFrame:
    display = df.copy()
    for column in display.select_dtypes(include="number").columns:
        display[column] = display[column].round(2)
    for column in display.select_dtypes(exclude="number").columns:
        display[column] = display[column].fillna("")
    return display


def _trend_label(first, last) -> str:
    if pd.isna(first) or pd.isna(last):
        return "Missing"
    if last > first:
        return "Up"
    if last < first:
        return "Down"
    return "Flat"
