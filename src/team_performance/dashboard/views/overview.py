import numpy as np
import plotly.graph_objects as go
import streamlit as st

from team_performance.dashboard.logic.threshold_70 import get_threshold_info
from team_performance.dashboard.logic.threshold_70_trip import get_trip_threshold_info
from team_performance.dashboard.logic.wpi_trip import build_trip_wpi_leaderboard


def render_overview(df, is_sites=False):
    st.subheader("Executive Overview")

    st.info("Actions represent every single state update: merged, rejected, high confidence, and stamped.")
    col1_a, col2_a, col3_a, col4_a, col5_a = st.columns(5)

    col1_a.metric(
        "Total Tickets" if is_sites else "Total Tickets (Actions)",
        int(df["total_ticket_resolve_count"].sum()),
    )
    col2_a.metric(
        "Avg Engage / Site" if is_sites else "Avg Engage / Actions",
        round(df["engage_per_ticket"].mean(), 2),
    )
    col3_a.metric("Avg WPI", round(df["WPI"].mean(), 2) if "WPI" in df.columns else "N/A")

    bucket_40_act, _, _ = get_threshold_info(df, 40)
    bucket_70_act, _, _ = get_threshold_info(df, 70)
    col4_a.metric("40% Action Completion", bucket_40_act)
    col5_a.metric("70% Action Completion", bucket_70_act)

    st.markdown("<br>", unsafe_allow_html=True)

    if not is_sites:
        st.info("Trips represent a unique vehicle journey. One trip can contain multiple actions.")
        col1_b, col2_b, col3_b, col4_b, col5_b = st.columns(5)

        trip_total = int(df["total_ticket_trip_resolve_count"].sum()) if "total_ticket_trip_resolve_count" in df.columns else 0
        col1_b.metric("Total Unique Trips", trip_total)

        trip_denominator = df["total_ticket_trip_resolve_count"].sum() if "total_ticket_trip_resolve_count" in df.columns else 0
        if "engage_time_seconds" in df.columns and trip_denominator:
            avg_engage_trip_val = round(df["engage_time_seconds"].sum() / trip_denominator, 2)
        else:
            avg_engage_trip_val = "N/A"
        col2_b.metric("Avg Engage / Trip", avg_engage_trip_val)

        try:
            trip_lb = build_trip_wpi_leaderboard(df, "TOTAL")
            avg_trip_wpi_val = round(trip_lb["WPI"].mean(), 2) if not trip_lb.empty else "N/A"
        except Exception:
            avg_trip_wpi_val = "N/A"
        col3_b.metric("Avg WPI (Trip)", avg_trip_wpi_val)

        bucket_40_trip, _, _ = get_trip_threshold_info(df, 40)
        bucket_70_trip, _, _ = get_trip_threshold_info(df, 70)
        col4_b.metric("40% Trip Completion", bucket_40_trip)
        col5_b.metric("70% Trip Completion", bucket_70_trip)

    st.markdown("### Ticket Volume by Shift")
    shift_cols = ["total_ticket_resolve_count"]
    if not is_sites and "total_ticket_trip_resolve_count" in df.columns:
        shift_cols.append("total_ticket_trip_resolve_count")

    shift_df = df.groupby("shift_type", as_index=False)[shift_cols].sum()
    fig_shift = go.Figure()
    fig_shift.add_bar(
        name="Tickets" if is_sites else "Tickets (Actions)",
        x=shift_df["shift_type"],
        y=shift_df["total_ticket_resolve_count"],
        marker_color="#636EFA",
        text=shift_df["total_ticket_resolve_count"],
        textposition="outside",
    )
    if not is_sites and "total_ticket_trip_resolve_count" in shift_df.columns:
        fig_shift.add_bar(
            name="Tickets (Trips)",
            x=shift_df["shift_type"],
            y=shift_df["total_ticket_trip_resolve_count"],
            marker_color="#00CC96",
            text=shift_df["total_ticket_trip_resolve_count"],
            textposition="outside",
        )
    _apply_bar_layout(fig_shift, "Shift Type", "Ticket Count", height=390)
    st.plotly_chart(fig_shift, width="stretch", key="overview_shift_volume")
    with st.expander("View shift volume data"):
        st.dataframe(shift_df, width="stretch", hide_index=True)

    st.markdown("### Engagement Duration by Experience Band")
    df_temp = df.copy()
    if "engage_time_seconds" in df_temp.columns and "total_ticket_trip_resolve_count" in df_temp.columns:
        df_temp["engage_trip_per_ticket"] = (
            df_temp["engage_time_seconds"] / df_temp["total_ticket_trip_resolve_count"].replace(0, np.nan)
        ).fillna(0)
    else:
        df_temp["engage_trip_per_ticket"] = 0.0

    tenure_df = df_temp.groupby("threshold_tenure_days", as_index=False)[
        ["engage_per_ticket", "engage_trip_per_ticket"]
    ].mean()
    fig_tenure = go.Figure()
    fig_tenure.add_bar(
        name="Avg Engage / Site" if is_sites else "Avg Engage / Actions",
        x=tenure_df["threshold_tenure_days"],
        y=tenure_df["engage_per_ticket"],
        marker_color="#636EFA",
    )
    if not is_sites:
        fig_tenure.add_bar(
            name="Avg Engage / Trip",
            x=tenure_df["threshold_tenure_days"],
            y=tenure_df["engage_trip_per_ticket"],
            marker_color="#00CC96",
        )
    _apply_bar_layout(fig_tenure, "Experience Band", "Engagement Duration (sec)", height=390)
    st.plotly_chart(fig_tenure, width="stretch", key="overview_tenure_engagement")
    with st.expander("View experience band data"):
        st.dataframe(tenure_df, width="stretch", hide_index=True)

    st.markdown("### Engagement Duration by Shift Type")
    shift_engage_df = df_temp.groupby("shift_type", as_index=False)[
        ["engage_per_ticket", "engage_trip_per_ticket"]
    ].mean()
    fig_engage = go.Figure()
    fig_engage.add_bar(
        name="Avg Engage / Site" if is_sites else "Avg Engage / Actions",
        x=shift_engage_df["shift_type"],
        y=shift_engage_df["engage_per_ticket"],
        marker_color="#636EFA",
    )
    if not is_sites:
        fig_engage.add_bar(
            name="Avg Engage / Trip",
            x=shift_engage_df["shift_type"],
            y=shift_engage_df["engage_trip_per_ticket"],
            marker_color="#00CC96",
        )
    _apply_bar_layout(fig_engage, "Shift Type", "Engagement Duration (sec)", height=390)
    st.plotly_chart(fig_engage, width="stretch", key="overview_shift_engagement")
    with st.expander("View shift engagement data"):
        st.dataframe(shift_engage_df, width="stretch", hide_index=True)


def _apply_bar_layout(fig: go.Figure, x_title: str, y_title: str, height: int) -> None:
    fig.update_layout(
        barmode="group",
        xaxis_title=x_title,
        yaxis_title=y_title,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=height,
        legend=dict(orientation="h", y=1.12),
        margin=dict(t=45, b=45, l=45, r=20),
    )
