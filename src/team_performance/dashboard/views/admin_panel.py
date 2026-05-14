import streamlit as st
import pandas as pd

from team_performance.auth.permissions import requires_role
from team_performance.auth.models import get_all_users, get_all_roles, update_user_role
from team_performance.auth.audit import log_audit_event
from team_performance.auth.session_manager import get_current_user

@requires_role("Admin")
def render_admin_panel():
    st.markdown("## 🛡️ User Management Panel")
    st.caption("As an Administrator, you can view all registered users and modify their access levels.")
    
    users = get_all_users()
    if not users:
        st.warning("No users found in the database.")
        return
        
    # Display Users as a Dataframe
    df = pd.DataFrame(users)
    df = df[["username", "email", "role_name", "is_active", "created_at"]]
    df.columns = ["Username", "Email", "Current Role", "Active Status", "Account Created"]
    
    st.dataframe(df, width="stretch", hide_index=True)
    
    st.divider()
    st.markdown("### 🔄 Transfer / Change User Role")
    
    col1, col2, col3 = st.columns([2, 2, 1])
    
    with col1:
        target_username = st.selectbox(
            "Select User",
            options=[u["username"] for u in users]
        )
        
    with col2:
        roles = get_all_roles()
        
        # Pre-select the current role of the selected user
        current_role = next((u["role_name"] for u in users if u["username"] == target_username), "Viewer")
        try:
            role_index = roles.index(current_role)
        except ValueError:
            role_index = 0
            
        new_role = st.selectbox(
            "Select New Role Level",
            options=roles,
            index=role_index
        )
        
    with col3:
        st.write("") # Spacer for alignment
        st.write("") # Spacer for alignment
        if st.button("Update Role", type="primary", use_container_width=True):
            current_user = get_current_user()
            
            # Industry Standard: "Last Man Standing" Validation
            high_level_count = sum(
                1 for u in users 
                if u["role_name"] in {"Admin", "Developer"} and u["is_active"]
            )
            
            target_current_role = next((u["role_name"] for u in users if u["username"] == target_username), "Viewer")
            is_demoting_high_level = (target_current_role in {"Admin", "Developer"} and new_role not in {"Admin", "Developer"})
            
            if is_demoting_high_level and high_level_count <= 1:
                st.error("🚨 **Compliance Guardrail Activated**: You are attempting to demote the final remaining Administrator account. Enterprise architecture requires at least one active Admin/Developer to remain provisioned to prevent complete operational lockout.")
            elif current_role == new_role:
                st.info("User already has this role.")
            else:
                success = update_user_role(target_username, new_role)
                if success:
                    log_audit_event(
                        current_user.get("id"), 
                        "ROLE_CHANGED", 
                        f"User {current_user.get('username')} changed {target_username} role from {current_role} to {new_role}"
                    )
                    st.success(f"Successfully updated {target_username} to {new_role}!")
                    st.rerun()
                else:
                    st.error("Failed to update user role in the database.")
