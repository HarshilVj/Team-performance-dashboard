import functools
# pyrefly: ignore [missing-import]
import streamlit as st
from typing import Callable

from team_performance.auth.session_manager import get_current_user

# Define Role Hierarchy (Higher index = more permissions)
ROLE_HIERARCHY = {
    "Viewer": 1,
    "Analyst": 2,
    "Admin": 3,
    "Developer": 4
}

def has_minimum_role(required_role: str) -> bool:
    """Check if the current logged-in user meets the minimum role requirement."""
    
    user = get_current_user()
    if not user:
        return False
        
    user_role = user.get("role_name", "Viewer")
    
    user_level = ROLE_HIERARCHY.get(user_role, 0)
    required_level = ROLE_HIERARCHY.get(required_role, 0)
    
    return user_level >= required_level

def requires_role(minimum_role: str):
    """
    Decorator to protect Streamlit functions (views) based on user roles.
    If the user lacks the required role, it blocks rendering and displays an error.
    """
    def decorator(func: Callable):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            if has_minimum_role(minimum_role):
                return func(*args, **kwargs)
            else:
                st.error(f"⛔ Access Denied. You need at least '{minimum_role}' privileges to access this component.")
                # We do not use st.stop() here if this is an embedded UI element, 
                # but if protecting a full page view, st.stop() halts rendering.
                return None
        return wrapper
    return decorator
