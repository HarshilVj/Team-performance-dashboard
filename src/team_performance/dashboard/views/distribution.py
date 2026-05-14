import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from team_performance.dashboard.logic.engagement import (
    build_engagement_distribution,
    build_trip_engagement_distribution,
)


def render_distribution(df, is_sites=False):
    st.subheader("Engagement Distribution" if is_sites else "Engagement Distribution (Actions/Trips)")

    view = st.radio(
        "Select View",
        ["Total", "OT", "Regular"],
        horizontal=True,
        key="distribution_view_selector",
    )

    if view == "OT":
        df_view = df[df["shift_type"] == "OT"]
    elif view == "Regular":
        df_view = df[df["shift_type"] == "REGULAR"]
    else:
        df_view = df

    summary_df = build_engagement_distribution(df_view)
    st.markdown(f"### {view} {'Tickets' if is_sites else 'Actions'}")
    _render_pareto_distribution(
        summary_df,
        bucket_col="Engagement Bucket",
        title=f"{view} {'Ticket' if is_sites else 'Action'} Engagement Distribution",
        key="distribution_actions_chart",
        bar_color="#636EFA",
    )

    if not is_sites:
        summary_trip_df = build_trip_engagement_distribution(df_view)
        st.markdown(f"### {view} Trips")
        _render_pareto_distribution(
            summary_trip_df,
            bucket_col="Trip Engagement Bucket",
            title=f"{view} Trip Engagement Distribution",
            key="distribution_trips_chart",
            bar_color="#00CC96",
        )
    else:
        summary_trip_df = None

    st.markdown("### View Data Tables")
    if is_sites:
        with st.expander("Distribution Data"):
            st.dataframe(summary_df, width="stretch", hide_index=True)
    else:
        col1, col2 = st.columns(2)
        with col1:
            with st.expander("Action Distribution Data"):
                st.dataframe(summary_df, width="stretch", hide_index=True)
        with col2:
            with st.expander("Trip Distribution Data"):
                st.dataframe(summary_trip_df, width="stretch", hide_index=True)


def _render_pareto_distribution(summary_df, bucket_col: str, title: str, key: str, bar_color: str) -> None:
    if summary_df is None or summary_df.empty:
        st.info("No engagement bucket data available for this selection.")
        return

    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_bar(
        x=summary_df[bucket_col],
        y=summary_df["Percentage (%)"],
        name="Volume %",
        marker_color=bar_color,
        text=summary_df["Percentage (%)"].map(lambda value: f"{value:.1f}%"),
        textposition="outside",
        hovertemplate="%{x}<br>Volume: %{y:.2f}%<extra></extra>",
        secondary_y=False,
    )
    fig.add_scatter(
        x=summary_df[bucket_col],
        y=summary_df["Cumulative Percentage (%)"],
        name="Cumulative %",
        mode="lines+markers+text",
        line=dict(color="#EF553B", width=3),
        marker=dict(size=8),
        text=summary_df["Cumulative Percentage (%)"].map(lambda value: f"{value:.1f}%"),
        textposition="top center",
        hovertemplate="%{x}<br>Cumulative: %{y:.2f}%<extra></extra>",
        secondary_y=True,
    )
    fig.update_layout(
        title=title,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=480,
        legend=dict(orientation="h", y=1.12),
        margin=dict(t=65, b=95, l=45, r=45),
        xaxis=dict(title="Engagement Bucket", tickangle=-35),
    )
    fig.update_yaxes(title_text="Volume %", range=[0, max(5, summary_df["Percentage (%)"].max() * 1.25)], secondary_y=False)
    fig.update_yaxes(title_text="Cumulative %", range=[0, 105], secondary_y=True)
    st.plotly_chart(fig, width="stretch", key=key)
