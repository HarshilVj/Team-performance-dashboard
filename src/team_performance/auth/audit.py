import sqlite3
import uuid
from datetime import datetime
import json
import socket
from typing import Optional

from team_performance.auth.models import _get_auth_db_path

def _get_client_ip() -> str:
    """Attempt to resolve the client IP or hostname.
    In Streamlit, getting real client IPs requires deeply inspecting Tornado headers,
    which is complex. We use a placeholder or local hostname for simple deployments.
    """
    try:
        return socket.gethostname()
    except Exception:
        return "Unknown"

def log_audit_event(user_id: Optional[str], event_type: str, details_msg: str, **kwargs):
    """
    Securely log an immutable audit event to the database.
    
    Args:
        user_id: The UUID of the user (or None if pre-auth like a failed login).
        event_type: A standardized string like 'LOGIN_SUCCESS' or 'DATA_PURGE'.
        details_msg: A human-readable description.
        **kwargs: Any additional JSON serializable context.
    """
    event_id = str(uuid.uuid4())
    ip_address = _get_client_ip()
    
    details_dict = {"message": details_msg}
    details_dict.update(kwargs)
    
    try:
        with sqlite3.connect(_get_auth_db_path()) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO audit_logs (id, user_id, event_type, ip_address, details)
                VALUES (?, ?, ?, ?, ?)
            """, (event_id, user_id, event_type, ip_address, json.dumps(details_dict)))
            conn.commit()
    except Exception as e:
        # In enterprise systems, if audit logging fails, the transaction should usually fail.
        # For this implementation, we will print it to stderr to avoid crashing the UI if the DB is locked.
        print(f"CRITICAL: Failed to write audit log! {e}")
