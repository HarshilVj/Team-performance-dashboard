from __future__ import annotations

import argparse
import subprocess
from datetime import datetime, timedelta

import pytz

from team_performance.orchestration.production_pipeline import ProductionMonthRunner
from team_performance.settings import load_settings
from team_performance.utils.logging import configure_logging
from team_performance.auth.models import create_user, init_auth_db, get_all_users, update_user_role, delete_user
from team_performance.auth.hashing import hash_password
from team_performance.auth.audit import log_audit_event
import getpass


def _apply_db_overrides(args: argparse.Namespace):
    """Inject CLI overrides into os.environ so settings.interpolate_env finds them."""
    import os
    if getattr(args, "db_host", None): os.environ["DB_HOST"] = args.db_host
    if getattr(args, "db_user", None): os.environ["DB_USER"] = args.db_user
    if getattr(args, "db_pass", None): os.environ["DB_PASS"] = args.db_pass
    if getattr(args, "db_port", None): os.environ["DB_PORT"] = args.db_port
    if getattr(args, "db_name", None): os.environ["DB_NAME"] = args.db_name


def cmd_inspect(args: argparse.Namespace) -> int:
    _apply_db_overrides(args)
    settings = load_settings(args.config)
    print(f"Project root: {settings.root}")
    print(f"Dashboard app: {settings.path('paths.dashboard_app')}")
    print(f"Engine config: {settings.path('paths.engine_config')}")
    print(f"Runtime data: {settings.path('paths.data_dir')}")
    return 0


def cmd_run_month(args: argparse.Namespace) -> int:
    _apply_db_overrides(args)
    settings = load_settings(args.config)
    configure_logging(settings.root)
    job_id = getattr(args, "job_id", None)
    summary = ProductionMonthRunner(settings, job_id=job_id).run_month(
        int(args.year),
        int(args.month),
        force_extract=bool(args.force_extract),
    )
    print(f"Modern month run complete: {summary['year']}-{summary['month']:02d}")
    print(f"Days processed: {summary['days']}")
    print(f"Final rows: {summary['final_rows']}")
    if job_id:
        try:
            from team_performance.auth.models import release_db_lock
            release_db_lock(job_id, final_status="COMPLETED", final_message="Completed successfully")
        except Exception:
            pass
    return 0


def cmd_extract_day(args: argparse.Namespace) -> int:
    _apply_db_overrides(args)
    settings = load_settings(args.config)
    configure_logging(settings.root)
    target_date = datetime.strptime(args.date, "%Y-%m-%d").date()
    summary = ProductionMonthRunner(settings).extract_day(
        target_date,
        force_extract=bool(args.force_extract),
    )
    print(f"Daily DB extraction complete: {summary['date']}")
    print(f"Batch file: {summary['batch_path']}")
    print(f"Rows: {'cached' if summary['rows'] is None else summary['rows']}")
    print(f"Reused existing batch: {summary['reused']}")
    print(f"Reused raw extract: {summary['reused_raw']}")
    return 0


def cmd_extract_yesterday(args: argparse.Namespace) -> int:
    _apply_db_overrides(args)
    settings = load_settings(args.config)
    timezone_name = settings.get("project.timezone", "Asia/Kolkata")
    try:
        timezone = pytz.timezone(timezone_name)
    except pytz.UnknownTimeZoneError:
        timezone = pytz.UTC

    yesterday = datetime.now(timezone).date() - timedelta(days=1)
    args.date = yesterday.isoformat()
    return cmd_extract_day(args)


def cmd_dashboard(args: argparse.Namespace) -> int:
    settings = load_settings(args.config)
    dashboard_app = settings.path("paths.dashboard_app")
    return subprocess.call(["streamlit", "run", str(dashboard_app)], cwd=settings.root)


def cmd_create_admin(args: argparse.Namespace) -> int:
    """CLI utility to securely provision the initial admin account."""
    print("=== Secure Admin Provisioning ===")
    init_auth_db()
    
    username = input("Enter admin username: ").strip()
    if not username:
        print("Error: Username cannot be empty.")
        return 1
        
    email = input("Enter admin email: ").strip()
    
    password = getpass.getpass("Enter secure password: ")
    confirm_password = getpass.getpass("Confirm password: ")
    
    if password != confirm_password:
        print("Error: Passwords do not match.")
        return 1
        
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return 1
        
    hashed_pw = hash_password(password)
    
    try:
        success = create_user(username, email, hashed_pw, "Admin")
        if success:
            print(f"Success: Administrator '{username}' created. You can now log into the dashboard.")
            return 0
        else:
            print(f"Error: User '{username}' or email '{email}' already exists.")
            return 1
    except Exception as e:
        print(f"Database error: {e}")
        return 1


def cmd_list_users(args: argparse.Namespace) -> int:
    """CLI utility to list all existing users."""
    print("=== System Users ===")
    init_auth_db()
    users = get_all_users()
    
    if not users:
        print("No users found.")
        return 0
        
    print(f"Total Users: {len(users)}\n")
    print(f"{'Username':<35} | {'Role':<15} | {'Active':<8} | {'Created At'}")
    print("-" * 80)
    
    for u in users:
        status = "Yes" if u['is_active'] else "No"
        print(f"{u['username']:<35} | {u['role_name']:<15} | {status:<8} | {u['created_at']}")
        
    return 0


def cmd_create_developer(args: argparse.Namespace) -> int:
    """CLI utility to securely provision a top-level Developer account."""
    print("=== Secure Developer Provisioning ===")
    init_auth_db()
    
    username = input("Enter developer username: ").strip()
    if not username:
        print("Error: Username cannot be empty.")
        return 1
        
    email = input("Enter developer email: ").strip()
    
    password = getpass.getpass("Enter secure password: ")
    confirm_password = getpass.getpass("Confirm password: ")
    
    if password != confirm_password:
        print("Error: Passwords do not match.")
        return 1
        
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return 1
        
    hashed_pw = hash_password(password)
    
    try:
        success = create_user(username, email, hashed_pw, "Developer")
        if success:
            print(f"Success: Top-level Developer '{username}' provisioned.")
            return 0
        else:
            print(f"Error: User '{username}' or email '{email}' already exists.")
            return 1
    except Exception as e:
        print(f"Database error: {e}")
        return 1


def cmd_create_analyst(args: argparse.Namespace) -> int:
    """CLI utility to securely provision a Level 2 Analyst account."""
    print("=== Secure Analyst Provisioning ===")
    init_auth_db()
    
    username = input("Enter analyst username: ").strip()
    if not username:
        print("Error: Username cannot be empty.")
        return 1
        
    email = input("Enter analyst email: ").strip()
    
    password = getpass.getpass("Enter secure password: ")
    confirm_password = getpass.getpass("Confirm password: ")
    
    if password != confirm_password:
        print("Error: Passwords do not match.")
        return 1
        
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return 1
        
    hashed_pw = hash_password(password)
    
    try:
        success = create_user(username, email, hashed_pw, "Analyst")
        if success:
            print(f"Success: Level 2 Analyst '{username}' provisioned.")
            return 0
        else:
            print(f"Error: User '{username}' or email '{email}' already exists.")
            return 1
    except Exception as e:
        print(f"Database error: {e}")
        return 1


def cmd_create_viewer(args: argparse.Namespace) -> int:
    """CLI utility to securely provision a Level 1 Viewer account."""
    print("=== Secure Viewer Provisioning ===")
    init_auth_db()
    
    username = input("Enter viewer username: ").strip()
    if not username:
        print("Error: Username cannot be empty.")
        return 1
        
    email = input("Enter viewer email: ").strip()
    
    password = getpass.getpass("Enter secure password: ")
    confirm_password = getpass.getpass("Confirm password: ")
    
    if password != confirm_password:
        print("Error: Passwords do not match.")
        return 1
        
    if len(password) < 8:
        print("Error: Password must be at least 8 characters long.")
        return 1
        
    hashed_pw = hash_password(password)
    
    try:
        success = create_user(username, email, hashed_pw, "Viewer")
        if success:
            print(f"Success: Level 1 Viewer '{username}' provisioned.")
            return 0
        else:
            print(f"Error: User '{username}' or email '{email}' already exists.")
            return 1
    except Exception as e:
        print(f"Database error: {e}")
        return 1


def cmd_set_role(args: argparse.Namespace) -> int:
    """CLI utility to update an existing user's role directly."""
    print(f"=== Role Assignment: {args.username} -> {args.role} ===")
    init_auth_db()
    
    users = get_all_users()
    target_user = next((u for u in users if u["username"] == args.username), None)
    
    if not target_user:
        print(f"Error: User '{args.username}' does not exist in the database.")
        return 1
        
    current_role = target_user["role_name"]
    if current_role == args.role:
        print(f"Info: User '{args.username}' is already assigned to role '{args.role}'.")
        return 0
        
    # Industry Standard: "Last Man Standing" Validation for CLI overrides
    high_level_count = sum(
        1 for u in users 
        if u["role_name"] in {"Admin", "Developer"} and u["is_active"]
    )
    is_demoting_high_level = (current_role in {"Admin", "Developer"} and args.role not in {"Admin", "Developer"})
    
    if is_demoting_high_level and high_level_count <= 1:
        print("Error: Compliance Guardrail Activated.")
        print("Cannot demote the final Administrator/Developer account. System must maintain at least one top-level user.")
        return 1
        
    success = update_user_role(args.username, args.role)
    if success:
        try:
            os_user = getpass.getuser()
        except Exception:
            os_user = "unknown_terminal_user"
            
        log_audit_event(
            "SYSTEM_CLI", 
            "ROLE_CHANGED", 
            f"OS User '{os_user}' changed role for '{args.username}' from '{current_role}' to '{args.role}' via terminal override"
        )
        print(f"Success: Updated role for '{args.username}' from '{current_role}' to '{args.role}'.")
        print(f"Audit Log committed successfully under context entity: SYSTEM_CLI ({os_user})")
        return 0
    else:
        print(f"Error: Failed to update role. Verify that '{args.role}' is a valid system role level.")
        return 1


def cmd_delete_user(args: argparse.Namespace) -> int:
    """CLI utility to permanently remove an existing user from the system database."""
    print(f"=== Destructive Purge: Deleting user '{args.username}' ===")
    init_auth_db()
    
    users = get_all_users()
    target_user = next((u for u in users if u["username"] == args.username), None)
    
    if not target_user:
        print(f"Error: User '{args.username}' does not exist in the database.")
        return 1
        
    # Compliance Guardrail: Enforce "Last Man Standing" safety
    high_level_count = sum(
        1 for u in users 
        if u["role_name"] in {"Admin", "Developer"} and u["is_active"]
    )
    is_deleting_high_level = target_user["role_name"] in {"Admin", "Developer"}
    
    if is_deleting_high_level and high_level_count <= 1:
        print("Error: Compliance Guardrail Activated.")
        print("Cannot destroy the final Administrator/Developer account. System must maintain at least one top-level operator.")
        return 1
        
    success = delete_user(args.username)
    if success:
        try:
            import getpass
            os_user = getpass.getuser()
        except Exception:
            os_user = "unknown_terminal_user"
            
        log_audit_event(
            "SYSTEM_CLI", 
            "USER_DELETED", 
            f"OS User '{os_user}' permanently deleted user account '{args.username}' (Role: {target_user['role_name']}) via terminal override"
        )
        print(f"Success: User account '{args.username}' has been permanently purged.")
        print(f"Audit Log committed successfully under context entity: SYSTEM_CLI ({os_user})")
        return 0
    else:
        print(f"Error: Failed to delete user '{args.username}'.")
        return 1

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="team-performance")
    parser.add_argument("--config", default=None, help="Path to unified config/config.yaml.")
    
    # Global Database Overrides
    parser.add_argument("--db-host", help="Override DB_HOST environment variable.")
    parser.add_argument("--db-user", help="Override DB_USER environment variable.")
    parser.add_argument("--db-pass", help="Override DB_PASS environment variable.")
    parser.add_argument("--db-port", help="Override DB_PORT environment variable.")
    parser.add_argument("--db-name", help="Override DB_NAME environment variable.")

    sub = parser.add_subparsers(dest="command", required=True)

    inspect_parser = sub.add_parser("inspect")
    inspect_parser.set_defaults(func=cmd_inspect)

    run_month_parser = sub.add_parser("run-month")
    run_month_parser.add_argument("--year", required=True)
    run_month_parser.add_argument("--month", required=True)
    run_month_parser.add_argument(
        "--force-extract",
        action="store_true",
        help="Re-extract all DB days even if daily performance batches already exist.",
    )
    run_month_parser.add_argument("--job-id", default=None, help="Tracking ID to update pipeline telemetry natively in auth.db")
    run_month_parser.set_defaults(func=cmd_run_month)

    extract_day_parser = sub.add_parser("extract-day")
    extract_day_parser.add_argument("--date", required=True, help="Date to extract in YYYY-MM-DD format.")
    extract_day_parser.add_argument(
        "--force-extract",
        action="store_true",
        help="Re-extract this DB day even if the daily performance batch already exists.",
    )
    extract_day_parser.set_defaults(func=cmd_extract_day)

    extract_yesterday_parser = sub.add_parser("extract-yesterday")
    extract_yesterday_parser.add_argument(
        "--force-extract",
        action="store_true",
        help="Re-extract yesterday even if the daily performance batch already exists.",
    )
    extract_yesterday_parser.set_defaults(func=cmd_extract_yesterday)

    dashboard_parser = sub.add_parser("dashboard")
    dashboard_parser.set_defaults(func=cmd_dashboard)

    create_admin_parser = sub.add_parser("create-admin", help="Provision the initial Super Admin account")
    create_admin_parser.set_defaults(func=cmd_create_admin)

    create_developer_parser = sub.add_parser("create-developer", help="Provision a top-tier Developer account")
    create_developer_parser.set_defaults(func=cmd_create_developer)

    create_analyst_parser = sub.add_parser("create-analyst", help="Provision a Level 2 Analyst account")
    create_analyst_parser.set_defaults(func=cmd_create_analyst)

    create_viewer_parser = sub.add_parser("create-viewer", help="Provision a Level 1 Viewer account")
    create_viewer_parser.set_defaults(func=cmd_create_viewer)

    list_users_parser = sub.add_parser("list-users", help="List all users in the system")
    list_users_parser.set_defaults(func=cmd_list_users)

    set_role_parser = sub.add_parser("set-role", help="Update/change an existing user's permission level")
    set_role_parser.add_argument("--username", required=True, help="Target username to update")
    set_role_parser.add_argument("--role", required=True, choices=["Viewer", "Analyst", "Admin", "Developer"], help="New role level to assign")
    set_role_parser.set_defaults(func=cmd_set_role)

    delete_user_parser = sub.add_parser("delete-user", help="Permanently destroy an existing user account")
    delete_user_parser.add_argument("--username", required=True, help="Target username to destroy")
    delete_user_parser.set_defaults(func=cmd_delete_user)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
