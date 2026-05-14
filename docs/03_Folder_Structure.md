# 03. Folder Structure Documentation

## Project Root Layout

```text
Team_Performance_Dashboard(Official)/
├── config/             # Unified YAML configurations
├── docs/               # Technical KT Documentation suite
├── src/                # Main Source Code (Package Root)
│   └── team_performance/
│       ├── auth/       # Security Engine Layer (RBAC & Auth Broker)
│       │   ├── models.py          # Relational State schemas & atomic API locks
│       │   ├── permissions.py     # Hierarchical Clearance rules
│       │   ├── session_manager.py # Identity Token validation contexts
│       │   └── utils.py           # Password salt hash engines
│       ├── cli.py      # Standalone Process Core Entry point
│       ├── dashboard/  # Streamlit Client Layer
│       ├── engine/     # Data Transformation Layer (The Math)
│       ├── extraction/ # Database Access Layer
│       └── orchestration/# Detached Task Pipeline Queue Layer
├── tests/              # Pytest Validation Suite
├── var/                # RUNTIME DATA LAKES (Excluded from Git)
│   ├── auth.db         # Persistent Relational Identity & Lock Status Lake
│   ├── log/            # Non-blocking Stream Sinks (engine_tail.log)
│   ├── output/         # Gold Layer Parquet Files
│   ├── raw/            # Bronze Layer (Batches & Uploads)
│   └── run_state/      # Deprecated File-Based Pipeline tracking
├── app.py              # Main Entry point for Streamlit App routing
├── Dockerfile          # Containerization scripts for staging/production
├── Jenkinsfile         # CI/CD and Daily Scheduled Cron extractions
├── pyproject.toml      # Standardized Package setup configurations
└── requirements.txt    # Frozen execution library dependencies
```

---

## Detailed Directory Breakdown

### `/config`
*   **config.yaml**: The single source of truth for all paths, team names, and global settings.
*   **engine.yaml**: Specific parameters for the ETL pipeline (batch sizes, timeouts).

### `/src/team_performance/auth`
*   **`models.py`**: Interacts directly with the centralized `auth.db` SQLite state store. Manages single-threaded atomic tasks via `acquire_db_lock` and updates sub-process progress bars via `update_job_progress`.
*   **`permissions.py`**: Implements the granular clearance validation frameworks using the custom `@requires_role` decorator (`Viewer` < `Analyst` < `Admin` < `Developer`).
*   **`session_manager.py`**: Manages current authenticated user contexts inside live Streamlit session layouts alongside timeout checks.

### `/src/team_performance/dashboard`
*   **`app.py`**: The main UI router. Integrates session gates, rendering headers, dynamic context sidebars, and authenticated section mappings.
*   **`filters/`**: Shared sidebar logic and data filtering functions.
*   **`loaders/`**: Responsible for reading Parquet files from the Gold layer. Includes schema validation.
*   **`logic/`**: UI-specific display logic (ranking, chart preparation).
*   **`views/`**: Individual dashboard screens (Heatmaps, Leaderboards, Overviews, Login Gateways, and Admin Consoles).

### `/src/team_performance/engine`
*   **`orchestrator.py`**: The core "brain" of the ETL. It coordinates between raw extraction and final merging.
*   **`processors/`**: Specialized modules for different data types.
    *   **`wpi_compute.py`**: The official mathematical formula for WPI calculation.
    *   **`fix_data.py`**: Fixes timeline overlaps and sequence errors in raw logs.
    *   **`consolidator.py`**: Merges DB, HR, and PSA data into one wide table.

### `/src/team_performance/extraction`
*   **`db.py`**: Handles database connections, raw SQL executions, and atomic thread-safe replacements (`shutil.move`) protecting against Windows file locking errors.
*   **`queries/`**: Contains raw `.sql` files for optimized database pulls.

### `/var` (The Data Warehouse & Identity Broker)
*   **`auth.db`**: The centralized operational state machine. Contains `users`, `roles`, `audit_logs`, `etl_jobs`, and `execution_lock` tables.
*   **`/log/engine_tail.log`**: Physical stream target for detached background subprocess stdout execution logs.
*   **`/raw/batches/`**: Stores daily DB extractions organized by date (e.g., `20260315/`).
*   **`/raw/monthly_uploads/`**: Stores files uploaded via the "Data Upload" tab.
*   **`/output/`**: The target for all final Parquet files. This is where the dashboard reads from.

---

## Important File Responsibilities

| File | Purpose | Main Consumer |
| :--- | :--- | :--- |
| `cli.py` | Command-line interface core for detached executions. | Detached Subprocesses / DevOps |
| `app.py` | Router and session check gate for the Streamlit dashboard. | End Users |
| `models.py` | Relational locking status tracking assertions. | Pipeline Tasks / UI Monitors |
| `permissions.py` | Role clearance tree checking logic. | UI Component Screens |
| `orchestrator.py` | Manages the ETL state and sequence. | `cli.py` / `data_upload.py` |
| `wpi_compute.py` | Centralized WPI logic. | Engine Processors |
