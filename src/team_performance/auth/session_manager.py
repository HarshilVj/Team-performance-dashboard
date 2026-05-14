import time
from datetime import datetime
# pyrefly: ignore [missing-import]
import streamlit as st

# Expiration defaults to 30 minutes of inactivity
SESSION_TIMEOUT_SECONDS = 30 * 60

def init_session_state():
    """Ensure all required auth keys exist in Streamlit session_state."""
    if "authenticated" not in st.session_state:
        st.session_state["authenticated"] = False
    if "user_info" not in st.session_state:
        st.session_state["user_info"] = None
    if "last_activity" not in st.session_state:
        st.session_state["last_activity"] = 0

def login_user(user_data: dict):
    """Log a user in by securely injecting tokens into the session."""
    st.session_state["authenticated"] = True
    st.session_state["user_info"] = user_data
    st.session_state["last_activity"] = time.time()

def logout_user():
    """Clear the session completely."""
    st.session_state["authenticated"] = False
    st.session_state["user_info"] = None
    st.session_state["last_activity"] = 0
    st.rerun()

def check_session_timeout():
    """Validate if the user's session has expired due to inactivity."""
    if not st.session_state.get("authenticated"):
        return
        
    last_activity = st.session_state.get("last_activity", 0)
    current_time = time.time()
    
    if (current_time - last_activity) > SESSION_TIMEOUT_SECONDS:
        # Session expired
        st.session_state["authenticated"] = False
        st.session_state["user_info"] = None
        st.warning("Your session has expired due to inactivity. Please log in again.")
        time.sleep(2)
        st.rerun()
    else:
        # Update last activity to prevent timeout while actively clicking
        st.session_state["last_activity"] = current_time

def is_authenticated() -> bool:
    """Return True if a valid session exists."""
    return st.session_state.get("authenticated", False)

def get_current_user() -> dict:
    """Retrieve the current user dict from the session."""
    return st.session_state.get("user_info") or {}
