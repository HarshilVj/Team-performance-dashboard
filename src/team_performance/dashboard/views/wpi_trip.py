import streamlit as st
from team_performance.dashboard.logic.wpi_trip import build_trip_wpi_leaderboard

def render_wpi_trip(df):
    st.subheader(" WPI Leaderboard Trip")

    shift = st.radio(
        "Select Shift",
        ["TOTAL", "REGULAR", "OT"],
        horizontal=True,
        key="wpi_trip_shift_selector"
    )

    leaderboard_df = build_trip_wpi_leaderboard(df, shift)

    if leaderboard_df.empty:
        st.warning("No data available for this shift.")
        return

    # ---------------------------
    # QUICK KPIs (COUNTS ONLY)
    # ---------------------------
    col1, col2, col3, col4 = st.columns(4)

    col1.metric(
        "Top Performers ",
        (leaderboard_df["WPI_Stat_Category"] == "Top Performer ").sum()
    )
    col2.metric(
        "Core Performers ",
        (leaderboard_df["WPI_Stat_Category"] == "Core Performer ").sum()
    )
    col3.metric(
        "Needs Attention ",
        (leaderboard_df["WPI_Stat_Category"] == "Needs Attention ").sum()
    )
    col4.metric(
        "Total Trip Tickets ",
        leaderboard_df["total_ticket_trip_resolve_count"].sum()
    )

    # ---------------------------
    # LEADERBOARD TABLE
    # ---------------------------
    st.dataframe(
        leaderboard_df,
        width='stretch', hide_index=True
    )

    with st.expander(" How Trip WPI and Productive Percentage work"):
        st.markdown(
            """
            ### Trip WPI Categories
            - **Top Performer **  Top 15% ( 85th percentile)  
            - **Needs Attention **  Bottom 35%  
            - **Core Performer **  Everyone else  

            Percentiles are calculated **within the selected shift only**.
            
            ### Trip WPI Formula (Updated)
            **Trip WPI = (Volume  40%) + (Engage  30%) + (Productive %  30%)**
            
            - **Volume Score**: Normalized trip ticket resolution count
            - **Engage Score**: Inverse normalized engage time per trip ticket (lower is better)
            - **Productive Percentage**: Engagement efficiency score
            
            ### Productive Percentage
            **Formula**: `(Engage Time / Shift Hours)  100`
            
            Measures how much of shift time is spent actively engaging with tickets.
            - **Higher %** = More time spent on active ticket engagement
            - **Lower %** = More time spent on other activities
            """
        )

