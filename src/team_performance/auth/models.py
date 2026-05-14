import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List

from team_performance.dashboard.config.settings import settings

def _get_auth_db_path() -> Path:
    """Resolve the path to the auth database."""
    # Assuming settings has WORK_DIR or similar, if not we fall back to a local 'var' folder
    base_dir = Path(getattr(settings, "WORK_DIR", ".")).resolve()
    db_path = base_dir / "var" / "auth.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path

def init_auth_db():
    """Initialize the authentication SQLite database schema."""
    db_path = _get_auth_db_path()
    with sqlite3.connect(db_path) as conn:
        cursor = conn.cursor()
        
        # Create roles table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS roles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(50) UNIQUE NOT NULL,
                description TEXT
            )
        """)
        
        # Create users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id VARCHAR(36) PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(255) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role_id INTEGER REFERENCES roles(id),
                is_active BOOLEAN DEFAULT TRUE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create audit logs table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id VARCHAR(36) PRIMARY KEY,
                user_id VARCHAR(36),
                event_type VARCHAR(100),
                ip_address VARCHAR(45),
                details TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Seed default roles if they don't exist
        default_roles = [
            ("Viewer", "Read-only access to dashboards"),
            ("Analyst", "Can upload data and view dashboards"),
            ("Admin", "Full administrative access including destructive purges"),
            ("Developer", "System configuration and backend access")
        ]
        
        for role_name, desc in default_roles:
            cursor.execute("INSERT OR IGNORE INTO roles (name, description) VALUES (?, ?)", (role_name, desc))
            
        # Create ETL job status tracking table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS etl_job_status (
                job_id VARCHAR(36) PRIMARY KEY,
                target_period VARCHAR(20) NOT NULL,
                started_by_user_id VARCHAR(36) REFERENCES users(id),
                started_by_username VARCHAR(50),
                execution_status VARCHAR(20) NOT NULL,
                progress_percentage INTEGER DEFAULT 0,
                current_step_message TEXT,
                started_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        # Create unique atomic execution lock registry
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS execution_lock (
                lock_key VARCHAR(50) PRIMARY KEY,
                active_job_id VARCHAR(36) REFERENCES etl_job_status(job_id),
                assigned_pid INTEGER,
                heartbeat_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        conn.commit()

def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    """Retrieve a user record by username."""
    with sqlite3.connect(_get_auth_db_path()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
            SELECT u.*, r.name as role_name 
            FROM users u
            LEFT JOIN roles r ON u.role_id = r.id
            WHERE u.username = ?
        """, (username,))
        row = cursor.fetchone()
        return dict(row) if row else None

def create_user(username: str, email: str, password_hash: str, role_name: str) -> bool:
    """Create a new user with the specified role."""
    user_id = str(uuid.uuid4())
    
    with sqlite3.connect(_get_auth_db_path()) as conn:
        cursor = conn.cursor()
        
        # Get role ID
        cursor.execute("SELECT id FROM roles WHERE name = ?", (role_name,))
        role_row = cursor.fetchone()
        if not role_row:
            raise ValueError(f"Role '{role_name}' does not exist.")
            
        role_id = role_row[0]
        
        try:
            cursor.execute("""
                INSERT INTO users (id, username, email, password_hash, role_id)
                VALUES (?, ?, ?, ?, ?)
            """, (user_id, username, email, password_hash, role_id))
            conn.commit()
            return True
        except sqlite3.IntegrityError:
            # Username or email already exists
            return False

def get_all_users() -> List[Dict[str, Any]]:
    """Retrieve all users from the database."""
    with sqlite3.connect(_get_auth_db_path()) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute("""
            SELECT u.id, u.username, u.email, r.name as role_name, u.is_active, u.created_at
            FROM users u
            LEFT JOIN roles r ON u.role_id = r.id
            ORDER BY u.created_at DESC
        """)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

def get_all_roles() -> List[str]:
    """Retrieve all available role names."""
    with sqlite3.connect(_get_auth_db_path()) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM roles ORDER BY id ASC")
        return [row[0] for row in cursor.fetchall()]

def update_user_role(username: str, new_role_name: str) -> bool:
    """Update a user's role by username."""
    with sqlite3.connect(_get_auth_db_path()) as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM roles WHERE name = ?", (new_role_name,))
        role_row = cursor.fetchone()
        if not role_row:
            return False
            
        role_id = role_row[0]
        cursor.execute("UPDATE users SET role_id = ? WHERE username = ?", (role_id, username))
        conn.commit()
        return cursor.rowcount > 0


def delete_user(username: str) -> bool:
    """Permanently delete a user record by username."""
    with sqlite3.connect(_get_auth_db_path()) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM users WHERE username = ?", (username,))
        conn.commit()
        return cursor.rowcount > 0


def acquire_db_lock(job_id: str, target_period: str, user_id: Optional[str], username: Optional[str], pid: int) -> bool:
    """
    Atomically register a new ETL task run and secure the operational global pipeline lock.
    Returns True if successfully claimed, False if another job holds an unreleased lock.
    """
    init_auth_db()
    with sqlite3.connect(_get_auth_db_path()) as conn:
        cursor = conn.cursor()
        
        # Check if the singleton lock is currently occupied
        cursor.execute("SELECT active_job_id, assigned_pid FROM execution_lock WHERE lock_key = 'GLOBAL_ENGINE_LOCK'")
        lock_row = cursor.fetchone()
        
        if lock_row and lock_row[0]:
            # Lock exists, check if active
            return False
            
        # Create new job status record
        cursor.execute("""
            INSERT INTO etl_job_status (job_id, target_period, started_by_user_id, started_by_username, execution_status, progress_percentage, current_step_message)
            VALUES (?, ?, ?, ?, 'RUNNING', 0, 'Starting processing engine pipeline...')
        """, (job_id, target_period, user_id, username))
        
        # Atomically write lock mapping
        cursor.execute("""
            INSERT OR REPLACE INTO execution_lock (lock_key, active_job_id, assigned_pid, heartbeat_timestamp)
            VALUES ('GLOBAL_ENGINE_LOCK', ?, ?, CURRENT_TIMESTAMP)
        """, (job_id, pid))
        
        conn.commit()
        return True


def update_job_progress(job_id: str, status: str, percent: int, message: str) -> None:
    """Update progress percentage and message for an active engine pipeline run. Ensure record exists."""
    try:
        init_auth_db()
        with sqlite3.connect(_get_auth_db_path()) as conn:
            cursor = conn.cursor()
            # Ensure row exists so direct CLI updates work flawlessly
            cursor.execute("SELECT 1 FROM etl_job_status WHERE job_id = ?", (job_id,))
            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO etl_job_status (job_id, target_period, execution_status, progress_percentage, current_step_message)
                    VALUES (?, 'Standalone-CLI', ?, ?, ?)
                """, (job_id, status, percent, message))
            else:
                cursor.execute("""
                    UPDATE etl_job_status 
                    SET execution_status = ?, progress_percentage = ?, current_step_message = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE job_id = ?
                """, (status, percent, message, job_id))
            
            # Refresh heartbeat on lock mapping
            cursor.execute("""
                UPDATE execution_lock 
                SET heartbeat_timestamp = CURRENT_TIMESTAMP
                WHERE active_job_id = ? AND lock_key = 'GLOBAL_ENGINE_LOCK'
            """, (job_id,))
            conn.commit()
    except Exception as e:
        # Prevent database locks from interrupting pipeline calculations
        print(f"Engine Warning: Failed to emit tracking telemetry: {e}")


def release_db_lock(job_id: Optional[str] = None, final_status: str = "COMPLETED", final_message: str = "Pipeline completed successfully") -> None:
    """Safely clear the active operational global pipeline lock and seal the job history record."""
    try:
        with sqlite3.connect(_get_auth_db_path()) as conn:
            cursor = conn.cursor()
            
            if job_id:
                cursor.execute("""
                    UPDATE etl_job_status 
                    SET execution_status = ?, progress_percentage = 100, current_step_message = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE job_id = ?
                """, (final_status, final_message, job_id))
                
            cursor.execute("UPDATE execution_lock SET active_job_id = NULL, assigned_pid = NULL WHERE lock_key = 'GLOBAL_ENGINE_LOCK'")
            conn.commit()
    except Exception as e:
        print(f"Engine Warning: Failed to clear global lock block: {e}")


def get_active_job_status() -> Optional[Dict[str, Any]]:
    """Retrieve active lock and matching engine job parameters if currently running."""
    try:
        with sqlite3.connect(_get_auth_db_path()) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("""
                SELECT l.assigned_pid, l.heartbeat_timestamp, j.*
                FROM execution_lock l
                JOIN etl_job_status j ON l.active_job_id = j.job_id
                WHERE l.lock_key = 'GLOBAL_ENGINE_LOCK' AND l.active_job_id IS NOT NULL
            """)
            row = cursor.fetchone()
            return dict(row) if row else None
    except Exception:
        return None

