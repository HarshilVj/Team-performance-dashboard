import streamlit as st
from team_performance.dashboard.utils.file_utils import get_available_data_files

def get_selected_team_and_month():
    """
    Get the selected team and month from sidebar
    
    Returns:
        tuple: (selected_team, month_key)
    """
    st.sidebar.header(" Data Selection")
    
    # 1. Team selector
    team_options = ["Team (VSC, Stamping)", "Team (Sites)"]
    pending_team = st.session_state.pop("pending_team_selector", None)
    if pending_team in team_options:
        st.session_state["team_selector"] = pending_team

    selected_team = st.sidebar.selectbox(
        "Select Team",
        options=team_options,
        index=0,
        key="team_selector"
    )
    
    # 2. Get files for the selected team
    available_files = get_available_data_files(team=selected_team)
    
    if not available_files:
        st.sidebar.warning(f"No data files found for {selected_team}")
        return selected_team, None
    
    # Create display options
    month_options = {
        file_info['display_name']: file_info['month_key']
        for file_info in available_files
    }
    display_options = list(month_options.keys())
    pending_month = st.session_state.pop("pending_month_selector", None)
    if pending_month in month_options:
        st.session_state["month_selector"] = pending_month
    
    # 3. Month selector
    selected_display = st.sidebar.selectbox(
        "Select Month",
        options=display_options,
        index=0,  # Default to latest (first in sorted list)
        key="month_selector"
    )
    
    st.sidebar.markdown("---")
    
    return selected_team, month_options[selected_display]


def apply_sidebar_filters(df):
    st.sidebar.header(" Filters")

    # Shift Type
    shift = st.sidebar.multiselect(
        "Shift Type",
        options=sorted(df["shift_type"].unique()),
        default=sorted(df["shift_type"].unique())
    )
    df = df[df["shift_type"].isin(shift)]

    # Experience Band
    tenure = st.sidebar.multiselect(
        "Experience Band",
        options=df["threshold_tenure_days"].unique(),
        default=df["threshold_tenure_days"].unique()
    )
    df = df[df["threshold_tenure_days"].isin(tenure)]

    # Employee
    all_emps = sorted(df["employee_name"].unique())
    emp = st.sidebar.multiselect(
        "Employee",
        options=["Select All"] + all_emps,
        default=["Select All"]
    )
    if "Select All" in emp:
        df = df[df["employee_name"].isin(all_emps)]
    else:
        df = df[df["employee_name"].isin(emp)]

    # Low-volume filter (from WPI notebook)
    hide_low = st.sidebar.checkbox("Hide low-volume employees (<10 tickets)", True)
    if hide_low:
        df = df[df["total_ticket_resolve_count"] >= 10]

    # -------------------------------------------------
    # AI INSIGHTS (GEMINI) - SECURE BYOK HANDLING
    # -------------------------------------------------
    st.sidebar.markdown("---")
    st.sidebar.subheader("🧠 AI Insights (Gemini)")
    st.sidebar.caption("Generate automatic insights based on summarized metrics. (Raw sensitive data is not sent).")
    
    # Secure Session State integration
    custom_key = st.session_state.get("CUSTOM_GEMINI_KEY", "")
    
    with st.sidebar.expander("⚙️ Configure API Key", expanded=not bool(custom_key and custom_key.startswith("AIzaSy"))):
        new_key = st.text_input("Gemini API Key", value=custom_key, type="password", placeholder="AIzaSy...", help="Stored securely in volatile session memory.")
        if new_key != custom_key:
            if new_key and not new_key.startswith("AIzaSy"):
                st.error("Malformed key structure. Must start with 'AIzaSy'.")
            else:
                st.session_state["CUSTOM_GEMINI_KEY"] = new_key.strip()
                st.success("API Key saved to active session!")
                st.rerun()
    
    if st.sidebar.button("✨ Generate AI Insights", key="sidebar_ai_btn"):
        with st.sidebar.status("Analyzing dashboard data...", expanded=True) as status:
            from team_performance.dashboard.utils.data_summarizer import summarize_metrics
            from team_performance.dashboard.utils.gemini_api import generate_dashboard_insights
            
            summary_text = summarize_metrics(df) # Logic already handles Actions/Trips
            # Pass custom session-scoped key safely to the execution layer
            insights = generate_dashboard_insights(summary_text, custom_api_key=st.session_state.get("CUSTOM_GEMINI_KEY"))
            st.markdown(insights)
            status.update(label="Analysis Complete!", state="complete", expanded=True)

    # -------------------------------------------------
    # APP CONTROLS
    # -------------------------------------------------
    st.sidebar.markdown("---")
    if st.sidebar.button(" Clear Cache & Rerun"):
        st.cache_data.clear()
        st.cache_resource.clear()
        st.rerun()

    return df

