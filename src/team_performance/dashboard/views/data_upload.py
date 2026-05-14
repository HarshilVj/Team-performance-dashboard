from __future__ import annotations

import os
import json
import re
import shutil
import subprocess
import sys
import time
from calendar import month_abbr
from datetime import datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
# pyrefly: ignore [missing-import]
import streamlit as st

from team_performance.dashboard.config.settings import settings
from team_performance.auth.permissions import requires_role, has_minimum_role
from team_performance.auth.audit import log_audit_event
from team_performance.auth.session_manager import get_current_user
from team_performance.auth.models import acquire_db_lock, release_db_lock, get_active_job_status, _get_auth_db_path
import uuid
import sqlite3


UPLOAD_SPECS = [
    {
        "label": "Attendance Report",
        "target": "Attendance_Report.csv",
        "required": {"emp_id", "sqdate", "shift_in_time", "shift_end_time", "work_status"},
        "help": "Monthly attendance export used for shift time and attendance days.",
    },
    {
        "label": "Employee Info",
        "target": "Employee_info.csv",
        "required": {"name", "empid", "department_name", "reporting_manager", "doj"},
        "help": "Monthly HR employee master used for name, department, employee ID, manager, and DOJ.",
    },
    {
        "label": "PSA Report",
        "target": "PSA_Report.csv",
        "required": {"employee_name", "shift_type"},
        "one_of": [{"productive_time", "productive"}],
        "help": "Monthly PSA sheet used for productive minutes by employee and shift.",
    },
]

MONTH_OPTIONS = [(idx, month_abbr[idx]) for idx in range(1, 13)]
RUN_TIMEOUT_SECONDS = 60 * 60 * 3


def _dashboard_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path.cwd()


def _configured_path(key: str) -> Path | None:
    configured = settings.get(key)
    if not configured:
        return None
    path = Path(configured)
    if path.is_absolute():
        return path
    return (_project_root() / path).resolve()


def _resolve_raw_dir() -> Path:
    configured_path = _configured_path("data_sources.preferred_engine_raw_path")
    if configured_path and configured_path.exists():
        return configured_path

    raw_dir = _project_root() / "var" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    return raw_dir


def _resolve_output_dir() -> Path:
    configured_path = _configured_path("data_sources.preferred_engine_path")
    if configured_path and configured_path.exists():
        return configured_path

    output_dir = _project_root() / "var" / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


def _resolve_run_state_dir() -> Path:
    configured_path = _configured_path("paths.run_state")
    run_dir = configured_path or (_project_root() / "var" / "run_state")
    run_dir.mkdir(parents=True, exist_ok=True)
    return run_dir


def _normalize_column_name(column: str) -> str:
    return str(column).strip().lower().replace(" ", "_").replace("-", "_")


def _read_upload(uploaded_file) -> pd.DataFrame:
    suffix = Path(uploaded_file.name).suffix.lower()
    content = uploaded_file.getvalue()
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(BytesIO(content))
    return pd.read_csv(BytesIO(content))


def _validate_columns(df: pd.DataFrame, spec: dict) -> list[str]:
    normalized = {_normalize_column_name(column) for column in df.columns}
    errors = []

    missing = sorted(spec["required"] - normalized)
    if missing:
        errors.append("Missing required columns: " + ", ".join(missing))

    for options in spec.get("one_of", []):
        if not normalized.intersection(options):
            errors.append("One of these columns is required: " + ", ".join(sorted(options)))

    return errors


def _validate_content_target_month(df: pd.DataFrame, target_month: int, target_year: int) -> list[str]:
    errors = []
    date_col = None
    for col in df.columns:
        if _normalize_column_name(col) in {"sqdate", "shift_in_time", "date"}:
            date_col = col
            break
            
    if date_col and not df.empty:
        parsed_dates = pd.to_datetime(df[date_col], errors="coerce")
        valid_dates = parsed_dates.dropna()
        if not valid_dates.empty:
            file_months = set(valid_dates.dt.month)
            file_years = set(valid_dates.dt.year)
            if target_month not in file_months or target_year not in file_years:
                detected = [f"{month_abbr[m]} {y}" for m, y in zip(valid_dates.dt.month.unique(), valid_dates.dt.year.unique())]
                errors.append(
                    f"📅 **Date Mismatch**: Uploaded file contains records for **{', '.join(detected)}**, "
                    f"but Target Month is set to **{month_abbr[target_month]} {target_year}**."
                )
    return errors


def _validate_existing_file(path: Path, spec: dict, target_month: int, target_year: int) -> list[str]:
    if not path.exists():
        return ["File is missing"]
    try:
        if path.suffix.lower() in {".xlsx", ".xls"}:
            df = pd.read_excel(path, nrows=100)
        else:
            df = pd.read_csv(path, nrows=100)
    except Exception as exc:
        return [f"Could not read file: {exc}"]
    errors = _validate_columns(df, spec)
    errors.extend(_validate_content_target_month(df, target_month, target_year))
    return errors


def _save_upload(df: pd.DataFrame, target_path: Path, source_name: str, month_num: int, year: int) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    if target_path.exists():
        backup_dir = target_path.parent / "uploaded_backups"
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"{target_path.stem}_{stamp}{target_path.suffix}"
        target_path.replace(backup_path)

    df.to_csv(target_path, index=False)
    metadata_path = target_path.with_suffix(target_path.suffix + ".json")
    metadata = {
        "source_name": source_name,
        "target_file": target_path.name,
        "month": f"{year}-{month_num:02d}",
        "rows": int(len(df)),
        "columns": list(map(str, df.columns)),
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")


def _render_file_status(upload_dir: Path, spec: dict) -> None:
    target_path = upload_dir / spec["target"]
    if target_path.exists():
        modified = datetime.fromtimestamp(target_path.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
        st.caption(f"Selected month file: {target_path.name} | Last saved: {modified}")
    else:
        st.caption(f"Selected month file: missing | Expected name: {target_path.name}")


def _readiness_rows(upload_dir: Path, target_month: int, target_year: int) -> tuple[list[dict], bool]:
    rows = []
    all_ready = True
    for spec in UPLOAD_SPECS:
        path = upload_dir / spec["target"]
        errors = _validate_existing_file(path, spec, target_month, target_year)
        ready = not errors
        all_ready = all_ready and ready
        rows.append(
            {
                "Source": spec["label"],
                "File": spec["target"],
                "Status": "Ready" if ready else "Needs attention",
                "Detail": "OK" if ready else "; ".join(errors),
            }
        )
    return rows, all_ready


def _target_filename(month_num: int, year: int) -> str:
    return f"final({month_abbr[month_num]}-{year}).parquet"



def _target_sites_filename(month_num: int, year: int) -> str:
    return f"final_sites({month_abbr[month_num]}-{year}).parquet"


def _month_upload_dir(raw_dir: Path, month_num: int, year: int) -> Path:
    return raw_dir / "monthly_uploads" / f"{year}-{month_num:02d}"


def _parse_output_month(path: Path) -> tuple[int, int] | None:
    match = re.search(r"\(([A-Za-z]{3})-(\d{4})\)", path.name)
    if not match:
        return None
    month_lookup = {month_abbr[idx]: idx for idx in range(1, 13)}
    month_num = month_lookup.get(match.group(1))
    if not month_num:
        return None
    return int(match.group(2)), month_num


def _default_target_month_year() -> tuple[int, int]:
    output_dir = _resolve_output_dir()
    months = []
    for path in output_dir.glob("final(*).parquet"):
        parsed = _parse_output_month(path)
        if parsed:
            months.append(parsed)
    if months:
        year, month_num = max(months)
        if month_num == 12:
            return 1, year + 1
        return month_num + 1, year

    now = datetime.now()
    return now.month, now.year


def _copy_month_uploads_to_engine_raw(upload_dir: Path, raw_dir: Path) -> None:
    backup_dir = raw_dir / "canonical_backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    missing = []

    for spec in UPLOAD_SPECS:
        source = upload_dir / spec["target"]
        if not source.exists():
            missing.append(source)

    if missing:
        formatted = "\n".join(f"- {path.name}" for path in missing)
        raise FileNotFoundError(f"Missing selected month files:\n{formatted}")

    for spec in UPLOAD_SPECS:
        source = upload_dir / spec["target"]
        target = raw_dir / spec["target"]
        if target.exists():
            backup_path = backup_dir / f"{target.stem}_{stamp}{target.suffix}"
            shutil.copy2(target, backup_path)
        shutil.copy2(source, target)


def _lock_path() -> Path:
    return _resolve_run_state_dir() / "engine.lock"


def _status_path() -> Path:
    return _resolve_run_state_dir() / "engine_status.json"


def _write_run_status(**updates) -> None:
    status_path = _status_path()
    current = {}
    if status_path.exists():
        try:
            current = json.loads(status_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            current = {}
    current.update(updates)
    current["updated_at"] = datetime.now().isoformat(timespec="seconds")
    status_path.write_text(json.dumps(current, indent=2), encoding="utf-8")


def _read_run_status() -> dict:
    status_path = _status_path()
    if not status_path.exists():
        return {}
    try:
        return json.loads(status_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def _acquire_lock(lock_path: Path):
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return None

    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(f"started_at={datetime.now().isoformat(timespec='seconds')}\n")
        handle.write(f"pid={os.getpid()}\n")
    return lock_path


def _release_lock(lock_path: Path) -> None:
    try:
        lock_path.unlink()
    except FileNotFoundError:
        pass


def _tail(text: str, max_lines: int = 80) -> str:
    lines = text.splitlines()
    return "\n".join(lines[-max_lines:])


def _parse_progress_line(line: str) -> tuple[int, str] | None:
    if not line.startswith("PROGRESS|"):
        return None
    parts = line.split("|", 2)
    if len(parts) != 3:
        return None

    try:
        percent = int(parts[1])
    except ValueError:
        return None
    return max(0, min(100, percent)), parts[2].strip()


def _engine_command(month_num: int, year: int, force_extract: bool = False, job_id: Optional[str] = None) -> tuple[list[str], Path, dict[str, str]]:
    project_root = _project_root()
    env = os.environ.copy()
    src_path = str(project_root / "src")
    env["PYTHONPATH"] = src_path + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONUNBUFFERED"] = "1"
    command = [
        sys.executable,
        "-u",
        "-m",
        "team_performance.cli",
        "run-month",
        "--year",
        str(year),
        "--month",
        f"{month_num:02d}",
    ]
    if force_extract:
        command.append("--force-extract")
    if job_id:
        command.extend(["--job-id", job_id])
    return command, project_root, env


def _run_engine_live(month_num: int, year: int, force_extract: bool, log_box, heartbeat_box, progress_bar, job_id: Optional[str] = None) -> tuple[int, str]:
    command, project_root, env = _engine_command(month_num, year, force_extract=force_extract, job_id=job_id)
    started = time.monotonic()
    lines: list[str] = []
    current_percent = 0
    current_message = "Starting engine..."
    progress_bar.progress(current_percent, text=f"{current_percent}% - {current_message}")

    process = subprocess.Popen(
        command,
        cwd=project_root,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        bufsize=1,
    )
    
    # Assign true sub-process worker thread identifier directly to the central lock mapping
    if job_id:
        try:
            with sqlite3.connect(settings.path("paths.root") / "var" / "auth.db" if hasattr(settings, "path") else _get_auth_db_path()) as conn:
                conn.cursor().execute("UPDATE execution_lock SET assigned_pid = ? WHERE lock_key = 'GLOBAL_ENGINE_LOCK' AND active_job_id = ?", (process.pid, job_id))
                conn.commit()
        except Exception:
            pass

    _write_run_status(
        state="running",
        child_pid=process.pid,
        percent=current_percent,
        message=current_message,
        started_at=datetime.now().isoformat(timespec="seconds"),
    )

    assert process.stdout is not None
    for line in process.stdout:
        clean_line = line.rstrip()
        progress_event = _parse_progress_line(clean_line)
        if progress_event:
            current_percent, current_message = progress_event
            progress_bar.progress(current_percent, text=f"{current_percent}% - {current_message}")
            _write_run_status(state="running", child_pid=process.pid, percent=current_percent, message=current_message)
            log_line = None
        else:
            log_line = clean_line

        if log_line:
            lines.append(log_line)
        elapsed = int(time.monotonic() - started)
        last_activity = current_message if progress_event else (clean_line[-140:] if clean_line else "waiting")
        heartbeat_box.info(
            f"Engine is running... {current_percent}% complete, elapsed {elapsed // 60:02d}:{elapsed % 60:02d}. "
            f"Last activity: {last_activity}"
        )
        log_box.code(_tail("\n".join(lines), max_lines=80), language="text")

        # Yield execution trace briefly to Streamlit's WebSocket Server loop to prevent disconnect overlays
        time.sleep(0.01)

        if time.monotonic() - started > RUN_TIMEOUT_SECONDS:
            process.kill()
            raise subprocess.TimeoutExpired(command, RUN_TIMEOUT_SECONDS)

    return_code = process.wait()
    elapsed = int(time.monotonic() - started)
    if return_code == 0:
        progress_bar.progress(100, text="100% - Completed")
    _write_run_status(
        state="completed" if return_code == 0 else "failed",
        child_pid=process.pid,
        percent=100 if return_code == 0 else current_percent,
        message="Completed" if return_code == 0 else f"Failed with exit code {return_code}",
        exit_code=return_code,
    )
    heartbeat_box.info(f"Engine finished with exit code {return_code}. Total time {elapsed // 60:02d}:{elapsed % 60:02d}.")
    return return_code, "\n".join(lines)


def _render_month_selector() -> tuple[int, int]:
    default_month, default_year = _default_target_month_year()
    month_labels = [f"{label} ({idx:02d})" for idx, label in MONTH_OPTIONS]
    default_month_index = max(min(default_month - 1, 11), 0)
    month_label = st.selectbox("Target Month", month_labels, index=default_month_index)
    month_num = int(month_label.split("(")[-1].rstrip(")"))
    year = st.number_input("Target Year", min_value=2020, max_value=2100, value=default_year, step=1)
    return month_num, int(year)


def _render_execute_panel(raw_dir: Path, upload_dir: Path, month_num: int, year: int) -> None:
    st.subheader("Execute Monthly Engine")
    st.caption(f"Selected upload folder: {upload_dir}")

    output_dir = _resolve_output_dir()
    final_path = output_dir / _target_filename(month_num, year)
    sites_path = output_dir / _target_sites_filename(month_num, year)

    rows, all_ready = _readiness_rows(upload_dir, month_num, year)
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

    if final_path.exists() or sites_path.exists():
        st.warning(f"Output already exists for {month_abbr[month_num]} {year}. Running again may overwrite it.")

    force_extract = st.checkbox(
        "Refresh DB extraction for all days",
        value=False,
        help="Leave unchecked to reuse completed daily DB batches. Enable only when source DB data changed or you need a clean full rerun.",
    )

    # Intercept legacy file lock migration edge case
    lock_path = _lock_path()
    if lock_path.exists():
        try:
            lock_path.unlink()
        except OSError:
            pass

    # Query Active Production Registry Status
    active_status = get_active_job_status()
    is_engine_running = False
    
    if active_status:
        assigned_pid = active_status.get("assigned_pid")
        is_alive = True
        
        # Self-healing operational layer: Proactively verify process context liveness
        if assigned_pid:
            try:
                os.kill(int(assigned_pid), 0)
            except OSError:
                is_alive = False
                
        if not is_alive:
            # Subprocess terminated unexpectedly without releasing DB lock - recover natively
            release_db_lock(active_status.get("job_id"), final_status="FAILED", final_message="Process terminated unexpectedly (Auto-recovered)")
            st.rerun()
            return
            
        is_engine_running = True
        
        # Enterprise Grade UX Panel Rendering
        st.info("🔄 **Pipeline Engine Execution in Progress**", icon="⚙️")
        with st.container(border=True):
            cols = st.columns(3)
            cols[0].metric("Target Period", active_status.get("target_period", "Unknown"))
            cols[1].metric("Operator", active_status.get("started_by_username") or "System Task")
            cols[2].metric("Status", active_status.get("execution_status", "RUNNING"))
            
            percent = int(active_status.get("progress_percentage") or 0)
            msg = active_status.get("current_step_message") or "Processing pipeline batches..."
            st.progress(max(0, min(100, percent)), text=f"{percent}% - {msg}")
            
            st.caption(f"**Started At**: {active_status.get('started_at')} | **Last Telemetry Heartbeat**: {active_status.get('updated_at')}")
            if assigned_pid:
                st.caption(f"**Assigned Worker Thread PID**: {assigned_pid} (Verified Healthy)")
                
            # Read durable log sink to render detailed background execution trails dynamically
            log_sink_file = settings.path("paths.root") / "var" / "log" / "engine_tail.log" if hasattr(settings, "path") else Path(".") / "var" / "log" / "engine_tail.log"
            if log_sink_file.exists():
                try:
                    tail_content = _tail(log_sink_file.read_text(encoding="utf-8"), max_lines=40)
                    with st.expander("📝 **Live Detached Worker Execution Logs**", expanded=True):
                        st.code(tail_content, language="text")
                except Exception:
                    pass
                
            # Non-blocking automatic status refresh interval to track detached worker telemetry
            time.sleep(2)
            st.rerun()
                
        with st.expander("⚠️ **CAUTION: Administrative Lock Override**", expanded=False):
            st.markdown(
                "🚨 **HIGH RISK ACTION**: Clearing an active lock while the database engine is processing "
                "can cause **corrupted data partitions**, **race conditions**, or duplicate background writes.\n\n"
                "Verify process health via terminal logs before manually forcing override."
            )
            confirm_clear = st.checkbox("I confirm no engine process is running", key="confirm_clear_engine_lock")
            if st.button("Force Release Pipeline Lock Registry", disabled=not confirm_clear, type="primary"):
                release_db_lock(active_status.get("job_id"), final_status="FAILED", final_message="Lock manually cleared via administrative override")
                st.rerun()

    execute_disabled = (not all_ready) and (not is_engine_running)
    if not all_ready and not is_engine_running:
        st.warning("Upload and save all required source files before executing the engine.")

    button_label = "Engine Running..." if is_engine_running else "Execute Engine"

    if st.button(button_label, disabled=execute_disabled or is_engine_running, type="primary"):
        latest_rows, latest_ready = _readiness_rows(upload_dir, month_num, year)
        if not latest_ready:
            st.error("Cannot execute. Save all required files for the selected month first.")
            st.dataframe(pd.DataFrame(latest_rows), width="stretch", hide_index=True)
            return

        target_period_str = f"{year}-{month_num:02d}"
        job_id = str(uuid.uuid4())
        user_info = get_current_user()
        user_id = user_info.get("id")
        username = user_info.get("username")
        
        # Atomic request validation check at the Database Registry layer
        # Reserve slot with parent stream thread pid temporarily until sub-process boots
        claimed = acquire_db_lock(job_id, target_period_str, user_id, username, os.getpid())
        if not claimed:
            st.error("⛔ Pipeline execution block denied. Another engine run started just now. Please wait for it to complete.")
            st.rerun()
            return
            
        log_audit_event(user_id, "PIPELINE_EXECUTION_STARTED", f"Initiated modern ETL pipeline for {target_period_str} under signature {job_id}")

        try:
            # Copy source file uploads safely
            _copy_month_uploads_to_engine_raw(upload_dir, raw_dir)
        except FileNotFoundError as exc:
            st.error(str(exc))
            release_db_lock(job_id, final_status="FAILED", final_message="Input files missing")
            return

        command, project_root, env = _engine_command(month_num, year, force_extract=force_extract, job_id=job_id)
        
        # Industry Standard Detachment Architecture
        # Fire-and-forget: Launch true standalone OS process routing stdout to a durable log sink
        creationflags = 0
        if os.name == "nt":
            creationflags = 0x00000008 

        log_sink_dir = project_root / "var" / "log"
        log_sink_dir.mkdir(parents=True, exist_ok=True)
        log_sink_file = log_sink_dir / "engine_tail.log"
        
        # Reset log trail for fresh compilation batch
        try:
            log_sink_file.write_text(f"--- Detached ETL Engine Run Booted ({target_period_str}) ---\n", encoding="utf-8")
        except Exception:
            pass

        # Open non-blocking OS write handle to securely sink all child process stdout trails
        log_handle = open(log_sink_file, "a", encoding="utf-8")

        process = subprocess.Popen(
            command,
            cwd=project_root,
            env=env,
            creationflags=creationflags,
            stdin=subprocess.DEVNULL,
            stdout=log_handle,
            stderr=subprocess.STDOUT,
        )

        # Update absolute database Lock tracking record with true detached Process ID
        try:
            with sqlite3.connect(settings.path("paths.root") / "var" / "auth.db" if hasattr(settings, "path") else _get_auth_db_path()) as conn:
                conn.cursor().execute("UPDATE execution_lock SET assigned_pid = ? WHERE lock_key = 'GLOBAL_ENGINE_LOCK' AND active_job_id = ?", (process.pid, job_id))
                conn.commit()
        except Exception:
            pass

        st.success(f"🚀 Independent background processing engine launched successfully for {month_abbr[month_num]} {year}!")
        st.info("The task is running completely isolated from your browser tab. You can navigate away or refresh freely.")
        time.sleep(1.5)
        st.rerun()

    st.divider()
    with st.expander("🛠️ **Administrative Actions: Reset / Purge Period**", expanded=False):
        st.markdown(
            f"Need to restart processing for **{month_abbr[month_num]} {year}** from scratch? "
            "This action permanently deletes all staged uploads and final analytical outputs for this target period."
        )
        
        if not has_minimum_role("Admin"):
            st.error("⛔ You do not have Admin privileges to perform this destructive action.")
        else:
            confirm_purge = st.checkbox("I confirm permanent deletion of all staged files and outputs for this month", key=f"confirm_purge_{year}_{month_num}")
            
            if st.button("Permanently Purge Period Data", disabled=not confirm_purge, type="primary"):
                user = get_current_user()
                log_audit_event(user.get("id"), "DATA_PURGE_EXECUTED", f"Purged target period {month_abbr[month_num]} {year}")
                
                if upload_dir.exists():
                    shutil.rmtree(upload_dir, ignore_errors=True)
                if final_path.exists():
                    final_path.unlink(missing_ok=True)
                if sites_path.exists():
                    sites_path.unlink(missing_ok=True)
                st.cache_data.clear()
                _write_run_status(state="cleared", percent=0, message=f"Purged target period {month_abbr[month_num]} {year}")
                st.rerun()


@requires_role("Analyst")
def render_data_upload() -> None:
    st.subheader("Monthly Source Upload")
    raw_dir = _resolve_raw_dir()
    st.caption(f"Engine raw folder: {raw_dir}")

    month_num, year = _render_month_selector()
    upload_dir = _month_upload_dir(raw_dir, month_num, year)
    st.caption(f"Uploads for this run are stored in: {upload_dir}")

    for spec in UPLOAD_SPECS:
        with st.container(border=True):
            st.markdown(f"**{spec['label']}**")
            st.caption(spec["help"])
            _render_file_status(upload_dir, spec)

            uploaded_file = st.file_uploader(
                f"Upload {spec['label']}",
                type=["csv", "xlsx", "xls"],
                key=f"upload_{year}_{month_num:02d}_{spec['target']}",
            )

            if uploaded_file is None:
                continue

            try:
                df = _read_upload(uploaded_file)
            except Exception as exc:
                st.error(f"Could not read file: {exc}")
                continue

            errors = _validate_columns(df, spec)
            errors.extend(_validate_content_target_month(df, month_num, year))
            if errors:
                st.error("\n".join(errors))
                st.caption("Detected columns: " + ", ".join(map(str, df.columns)))
                continue

            st.success(f"Validated {len(df):,} rows.")
            st.dataframe(df.head(5), width="stretch")

            if st.button(f"Save {spec['label']}", key=f"save_{year}_{month_num:02d}_{spec['target']}"):
                target_path = upload_dir / spec["target"]
                _save_upload(df, target_path, uploaded_file.name, month_num, year)
                st.cache_data.clear()
                st.success(f"Saved for {month_abbr[month_num]} {year} as {target_path.name}.")

    st.divider()
    _render_execute_panel(raw_dir, upload_dir, month_num, year)

