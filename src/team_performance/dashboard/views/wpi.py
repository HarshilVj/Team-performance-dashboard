import streamlit as st
from team_performance.dashboard.logic.wpi import build_wpi_leaderboard
from team_performance.dashboard.logic.wpi_trip import build_trip_wpi_leaderboard
def render_wpi(df, is_sites=False):
    st.subheader(" WPI Leaderboard")

    shift = st.radio(
        "Select Shift",
        ["TOTAL", "REGULAR", "OT"],
        horizontal=True,
        key="wpi_shift_selector"
    )

    leaderboard_df = build_wpi_leaderboard(df, shift)
    if not is_sites:
        leaderboard_trip_df = build_trip_wpi_leaderboard(df, shift)

    if leaderboard_df.empty and (is_sites or leaderboard_trip_df.empty):
        st.warning("No data available for this shift.")
        return

    # ---------------------------
    # ---------------------------
    # QUICK KPIs (COUNTS ONLY)
    # ---------------------------
    st.markdown("### WPI Performance" if is_sites else "### Regular WPI Performance")
    col1, col2, col3, col4 = st.columns(4)

    if not leaderboard_df.empty:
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
            "Total Tickets ",
            leaderboard_df["total_ticket_resolve_count"].sum()
        )
    else:
        col1.metric("Top Performers ", 0)
        col2.metric("Core Performers ", 0)
        col3.metric("Needs Attention ", 0)
        col4.metric("Total Tickets ", 0)

    # ---------------------------
    # LEADERBOARD TABLE (REGULAR)
    # ---------------------------
    st.dataframe(
        leaderboard_df,
        width='stretch', hide_index=True
    )

    if not is_sites:
        # ---------------------------
        # QUICK KPIs (TRIP ONLY)
        # ---------------------------
        st.markdown("### Trip WPI Performance")
        col1_trip, col2_trip, col3_trip, col4_trip = st.columns(4)

        if not leaderboard_trip_df.empty:
            col1_trip.metric(
                "Top Performers ",
                (leaderboard_trip_df["WPI_Stat_Category"] == "Top Performer ").sum()
            )
            col2_trip.metric(
                "Core Performers ",
                (leaderboard_trip_df["WPI_Stat_Category"] == "Core Performer ").sum()
            )
            col3_trip.metric(
                "Needs Attention ",
                (leaderboard_trip_df["WPI_Stat_Category"] == "Needs Attention ").sum()
            )
            col4_trip.metric(
                "Total Trip Tickets ",
                leaderboard_trip_df["total_ticket_trip_resolve_count"].sum()
            )
        else:
            col1_trip.metric("Top Performers ", 0)
            col2_trip.metric("Core Performers ", 0)
            col3_trip.metric("Needs Attention ", 0)
            col4_trip.metric("Total Trip Tickets ", 0)

        # ---------------------------
        # LEADERBOARD TABLE (TRIP)
        # ---------------------------
        st.dataframe(
            leaderboard_trip_df,
            width='stretch', hide_index=True
        )

    with st.expander(" How WPI and Productive Percentage work"):
        st.markdown(
            f"""
            ### WPI Categories
            - **Top Performer **  Top 15% ( 85th percentile)  
            - **Needs Attention **  Bottom 35%  
            - **Core Performer **  Everyone else  

            Percentiles are calculated **within the selected shift only**.
            
            ### WPI Formula
            **WPI = (Volume  40%) + (Engage  30%) + (Productive %  30%)**
            
            - **Volume Score**: Normalized ticket resolution count
            - **Engage Score**: Inverse normalized engage time per ticket (lower is better)
            - **Productive Percentage**: Engagement efficiency score
            """
        )
        
        if not is_sites:
            st.markdown(
                """
                ### Trip WPI Formula
                **Trip WPI = (Volume  40%) + (Engage  30%) + (Productive %  30%)**
                
                - **Volume Score**: Normalized **trip** ticket resolution count
                - **Engage Score**: Inverse normalized engage time per **trip** ticket (lower is better)
                - **Productive Percentage**: Engagement efficiency score
                """
            )

        st.markdown(
            """
            ### Productive Percentage
            **Formula**: `(Engage Time / Shift Hours)  100`
            
            Measures how much of shift time is spent actively engaging with tickets.
            - **Higher %** = More time spent on active ticket engagement
            - **Lower %** = More time spent on other activities
            """
        )

