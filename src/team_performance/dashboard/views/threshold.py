import streamlit as st
import pandas as pd
from team_performance.dashboard.logic.threshold_70 import build_threshold_report
from team_performance.dashboard.logic.threshold_70_trip import build_trip_threshold_report

def render_threshold(df, is_sites=False):
    st.subheader(" 70% Threshold Intelligence")

    st.markdown(
        f"""
        This view shows **where 70% of total work is completed**
        across **shift types** and **tenure groups**, based strictly
        on engagement duration buckets.
        """
    )

    threshold_df = build_threshold_report(df)

    if is_sites:
        if threshold_df.empty:
            st.warning("No threshold data available.")
            return
        
        # Simplify headers for Sites
        header_tuples = [
            ("", "Category"),
            ("", "Completion Threshold"),
            ("Tickets", "Bucket Reached"),
            ("Tickets", "Actual Cumulative %"),
            ("Tickets", "Total Work Volume")
        ]
        threshold_df.columns = pd.MultiIndex.from_tuples(header_tuples)
        st.dataframe(threshold_df, width='stretch', hide_index=True)

    else:
        threshold_trip_df = build_trip_threshold_report(df)

        if threshold_df.empty and threshold_trip_df.empty:
            st.warning("No threshold data available.")
            return
        elif threshold_df.empty:
            st.dataframe(threshold_trip_df, width='stretch', hide_index=True)
            return
        elif threshold_trip_df.empty:
            st.dataframe(threshold_df, width='stretch', hide_index=True)
            return

        # Combine regular and trip tables on the common columns
        merged_df = pd.merge(
            threshold_df, 
            threshold_trip_df, 
            on=["Category", "Completion Threshold"], 
            how="outer",
            suffixes=('_reg', '_trip')
        )

        # Safely identify the potentially suffixed cumulative % columns
        col_reg_cum = "Actual Cumulative %_reg" if "Actual Cumulative %_reg" in merged_df.columns else "Actual Cumulative %"
        col_trip_cum = "Actual Cumulative %_trip" if "Actual Cumulative %_trip" in merged_df.columns else "Actual Cumulative %"

        # Ensure we arrange the columns in the correct layout order
        ordered_cols = [
            "Category", 
            "Completion Threshold", 
            "Bucket Reached", 
            col_reg_cum, 
            "Total Work Volume", 
            "Trip Bucket Reached", 
            col_trip_cum, 
            "Total Trip Work Volume"
        ]
        
        # Filter to only columns that safely exist
        existing_cols = [c for c in ordered_cols if c in merged_df.columns]
        merged_df = merged_df[existing_cols]

        # Dynamically build the Grouped Multi-level Headers
        header_tuples = []
        for col in existing_cols:
            if col in ["Category", "Completion Threshold"]:
                header_tuples.append(("", col))
            elif col in ["Bucket Reached", col_reg_cum, "Total Work Volume"]:
                display_name = "Actual Cumulative %" if "Cumulative %" in col else col
                header_tuples.append(("Actions", display_name))
            elif col in ["Trip Bucket Reached", col_trip_cum, "Total Trip Work Volume"]:
                display_name = "Actual Cumulative %" if "Cumulative %" in col else col
                header_tuples.append(("Trip", display_name))
            else:
                header_tuples.append(("Other", col))

        merged_df.columns = pd.MultiIndex.from_tuples(header_tuples)

        # ---------------------------
        # COMBINED SUMMARY TABLE
        # ---------------------------
        st.dataframe(
            merged_df,
            width='stretch', hide_index=True
        )

    # ---------------------------
    # QUICK INSIGHTS (NO NEW LOGIC)
    # ---------------------------
    with st.expander(" How to read this table"):
        st.markdown(
            """
            - **Bucket Reached**  Engagement duration bucket where cumulative work crosses 70%  
            - **Earlier bucket**  Faster overall resolution  
            - **Later bucket**  Slower resolution or higher complexity  
            - Compare **OT vs Regular** and **New vs Tenured** rows to spot efficiency gaps
            """
        )

