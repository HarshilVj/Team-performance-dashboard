import time
import streamlit as st
from team_performance.auth.models import get_user_by_username
from team_performance.auth.hashing import verify_password
from team_performance.auth.session_manager import login_user
from team_performance.auth.audit import log_audit_event

def render_login_page():
    """Render the secure login interface."""
    
    # Use columns to center the login box gracefully
    col1, col2, col3 = st.columns([1, 2, 1])
    
    with col2:
        st.markdown("<h1 style='text-align: center;'>🔒 Enterprise Login</h1>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center;'>Team Performance Dashboard</p>", unsafe_allow_html=True)
        st.divider()
        
        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Authenticate", use_container_width=True)
            
            if submitted:
                if not username or not password:
                    st.error("Please provide both username and password.")
                    return
                
                # Introduce a small artificial delay to mitigate brute-force timing attacks
                time.sleep(0.5)
                
                user = get_user_by_username(username)
                
                # Check user existence and active status
                if not user or not user.get("is_active"):
                    log_audit_event(None, "LOGIN_FAILED", "Invalid username or inactive account", username=username)
                    st.error("Authentication failed. Invalid username or password.")
                    return
                
                # Verify password using bcrypt
                if verify_password(password, user["password_hash"]):
                    # Strip sensitive hash from session memory immediately
                    del user["password_hash"]
                    
                    login_user(user)
                    log_audit_event(user["id"], "LOGIN_SUCCESS", f"User {username} logged in successfully.")
                    
                    st.success("Authentication successful! Redirecting...")
                    time.sleep(1)
                    st.rerun()
                else:
                    log_audit_event(user["id"], "LOGIN_FAILED", "Invalid password attempt")
                    st.error("Authentication failed. Invalid username or password.")
