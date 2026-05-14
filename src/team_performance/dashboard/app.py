# pyrefly: ignore [missing-import]
import streamlit as st

from team_performance.dashboard.filters.sidebar import (
    apply_sidebar_filters,
    get_selected_team_and_month,
)
from team_performance.dashboard.loaders.load_data import load_data
from team_performance.dashboard.utils.logger import log_info
from team_performance.dashboard.views.capacity import render_capacity
from team_performance.dashboard.views.data_upload import render_data_upload
from team_performance.dashboard.views.distribution import render_distribution
from team_performance.dashboard.views.heatmap import render_heatmap
from team_performance.dashboard.views.overview import render_overview
from team_performance.dashboard.views.threshold import render_threshold
from team_performance.dashboard.views.wpi import render_wpi

from team_performance.auth.session_manager import init_session_state, is_authenticated, check_session_timeout, get_current_user, logout_user
from team_performance.dashboard.views.login import render_login_page
from team_performance.dashboard.views.admin_panel import render_admin_panel
from team_performance.auth.permissions import has_minimum_role
from team_performance.auth.models import init_auth_db

# Initialize database schema if not exists (Safe to run multiple times)
init_auth_db()

def main() -> None:
    st.set_page_config(
        page_title="Team Performance Dashboard",
        layout="wide",
    )
    
    init_session_state()
    check_session_timeout()
    
    if not is_authenticated():
        render_login_page()
        return
        
    user = get_current_user()
    
    with st.sidebar:
        st.markdown(f"👤 **User:** {user.get('username')}")
        st.markdown(f"🛡️ **Role:** {user.get('role_name')}")
        if st.button("Logout", use_container_width=True):
            logout_user()
        st.divider()

    # Main dashboard logic
    selected_team, selected_month = get_selected_team_and_month()
    log_info(f"Dashboard selection resolved: team={selected_team}, month={selected_month}")

    if selected_month is None:
        render_data_upload()
        st.stop()

    df = load_data(month_key=selected_month, team=selected_team)
    log_info("Dashboard data loaded.")

    filtered_df = apply_sidebar_filters(df)
    log_info(f"Dashboard filters applied: rows={len(filtered_df)}")

    is_sites = "Sites" in selected_team
    # Restore admin tab permission mapping
    is_admin = has_minimum_role("Admin")
    section_labels = _section_labels(is_sites, is_admin)
    requested_section = st.query_params.get("section")
    section_index = (
        section_labels.index(requested_section)
        if requested_section in section_labels
        else 0
    )

    selected_section = st.radio(
        "Dashboard Section",
        section_labels,
        index=section_index,
        horizontal=True,
        key="dashboard_section",
    )
    if st.query_params.get("section") != selected_section:
        st.query_params["section"] = selected_section
    log_info(f"Dashboard section selected: {selected_section}")

    _render_section(
        selected_section=selected_section,
        filtered_df=filtered_df,
        is_sites=is_sites,
        selected_month=selected_month,
        selected_team=selected_team,
    )
    log_info(f"Dashboard render complete: {selected_section}")


def _section_labels(is_sites: bool, is_admin: bool = False) -> list[str]:
    if is_sites:
        labels = [
            "Executive Overview",
            "Engagement Distribution",
            "70% Threshold Intelligence",
            "Engagement Heatmap - Sites",
            "WPI Leaderboards",
            "Capacity & Utilization",
            "Monthly Comparison",
        ]
    else:
        labels = [
            "Executive Overview",
            "Engagement Distribution",
            "70% Threshold Intelligence",
            "Engagement Heatmap - Total Actions",
            "Engagement Heatmap - Total Trips",
            "WPI Leaderboards",
            "Capacity & Utilization",
            "Monthly Comparison",
        ]

    labels.append("Data Upload")
    if is_admin:
        labels.append("User Management")
        
    return labels


def _render_section(
    selected_section: str,
    filtered_df,
    is_sites: bool,
    selected_month: str,
    selected_team: str,
) -> None:
    if selected_section == "Executive Overview":
        render_overview(filtered_df, is_sites=is_sites)
    elif selected_section == "Engagement Distribution":
        render_distribution(filtered_df, is_sites=is_sites)
    elif selected_section == "70% Threshold Intelligence":
        render_threshold(filtered_df, is_sites=is_sites)
    elif selected_section == "Engagement Heatmap - Sites":
        render_heatmap(filtered_df, is_sites=True)
    elif selected_section == "Engagement Heatmap - Total Actions":
        render_heatmap(filtered_df)
    elif selected_section == "Engagement Heatmap - Total Trips":
        from team_performance.dashboard.views.heatmap_trip import render_heatmap_trip

        render_heatmap_trip(filtered_df)
    elif selected_section == "WPI Leaderboards":
        render_wpi(filtered_df, is_sites=is_sites)
    elif selected_section == "Capacity & Utilization":
        render_capacity(filtered_df, is_sites=is_sites)
    elif selected_section == "Monthly Comparison":
        try:
            from team_performance.dashboard.views.comparison import render_comparison

            render_comparison(selected_month, current_team=selected_team)
        except Exception as exc:
            st.error(f"Monthly Comparison error: {exc}")
            st.exception(exc)
    elif selected_section == "Data Upload":
        render_data_upload()
    elif selected_section == "User Management":
        render_admin_panel()
