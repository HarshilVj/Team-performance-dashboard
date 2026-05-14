import streamlit as st
from team_performance.dashboard.logic.threshold_70_trip import build_trip_threshold_report, get_trip_threshold_info

def render_threshold_trip(df):
    st.subheader(" 70% Threshold Intelligence Trip")

    st.markdown(
        """
        This view shows **where 70% of total trip work is completed**
        across **shift types** and **tenure groups**, based strictly
        on trip engagement duration buckets.
        """
    )
    
    # Calculate global 40% and 70% benchmarks
    bucket_40, pct_40, total_40 = get_trip_threshold_info(df, threshold_target=40)
    bucket_70, pct_70, total_70 = get_trip_threshold_info(df, threshold_target=70)
    
    # Display benchmarks
    col1, col2 = st.columns(2)
    with col1:
        st.metric("40% Trip Completion", bucket_40)
    with col2:
        st.metric("70% Trip Completion", bucket_70)
    st.markdown("---")

    threshold_df = build_trip_threshold_report(df)

    # ---------------------------
    # SUMMARY TABLE
    # ---------------------------
    st.dataframe(
        threshold_df,
        width='stretch', hide_index=True
    )

    # ---------------------------
    # QUICK INSIGHTS
    # ---------------------------
    with st.expander(" How to read this table"):
        st.markdown(
            """
            - **Trip Bucket Reached**  Trip engagement duration bucket where cumulative work crosses 70%  
            - **Earlier bucket**  Faster overall trip resolution  
            - **Later bucket**  Slower trip resolution or higher complexity  
            - Compare **OT vs Regular** and **New vs Tenured** rows to spot efficiency gaps
            """
        )

