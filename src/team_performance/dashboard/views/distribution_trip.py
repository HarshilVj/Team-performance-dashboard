import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from team_performance.dashboard.logic.engagement import build_trip_engagement_distribution


def render_distribution_trip(df):
    st.subheader("Engagement Distribution (Trips)")

    view = st.radio(
        "Select View",
        ["Total", "OT", "Regular"],
        horizontal=True,
        key="distribution_trip_view_selector",
    )

    if view == "OT":
        df_view = df[df["shift_type"] == "OT"]
    elif view == "Regular":
        df_view = df[df["shift_type"] == "REGULAR"]
    else:
        df_view = df

    summary_df = build_trip_engagement_distribution(df_view)

    if summary_df.empty:
        st.info("No trip engagement bucket data available for this selection.")
    else:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_bar(
            x=summary_df["Trip Engagement Bucket"],
            y=summary_df["Percentage (%)"],
            name="Volume %",
            marker_color="#00CC96",
            text=summary_df["Percentage (%)"].map(lambda value: f"{value:.1f}%"),
            textposition="outside",
            hovertemplate="%{x}<br>Volume: %{y:.2f}%<extra></extra>",
            secondary_y=False,
        )
        fig.add_scatter(
            x=summary_df["Trip Engagement Bucket"],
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
            title=f"{view} Trip Engagement Distribution",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=480,
            legend=dict(orientation="h", y=1.12),
            margin=dict(t=65, b=95, l=45, r=45),
            xaxis=dict(title="Trip Engagement Bucket", tickangle=-35),
        )
        fig.update_yaxes(title_text="Volume %", range=[0, max(5, summary_df["Percentage (%)"].max() * 1.25)], secondary_y=False)
        fig.update_yaxes(title_text="Cumulative %", range=[0, 105], secondary_y=True)
        st.plotly_chart(fig, width="stretch", key="distribution_trip_chart")

    with st.expander("View Trip Distribution Data"):
        st.dataframe(summary_df, width="stretch", hide_index=True)
