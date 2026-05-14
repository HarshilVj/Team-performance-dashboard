# 03. Folder Structure Documentation

## Project Root Layout

```text
Team_Performance_Dashboard(Official)/
├── config/             # Unified YAML configurations
├── docs/               # Technical KT Documentation
├── src/                # Main Source Code (Package Root)
│   └── team_performance/
│       ├── cli.py      # Entry point for Scheduled/Manual Engine runs
│       ├── dashboard/  # Streamlit UI Layer
│       ├── engine/     # Data Transformation Layer (The Math)
│       ├── extraction/ # Database Access Layer
│       └── orchestration/# Pipeline Management
├── tests/              # Pytest Suite
├── var/                # RUNTIME DATA (Excluded from Git)
│   ├── output/         # Gold Layer Parquet Files
│   ├── raw/            # Bronze Layer (Batches & Uploads)
│   └── run_state/      # Pipeline Locks & Progress Tracking
├── app.py              # Main Entry point for Streamlit run
├── Dockerfile          # Containerization for production
├── Jenkinsfile         # CI/CD and Automation logic
├── pyproject.toml      # Standard Python Package config
└── requirements.txt    # Frozen dependency list
```

---

## Detailed Directory Breakdown

### `/config`
*   **config.yaml**: The single source of truth for all paths, team names, and global settings.
*   **engine.yaml**: Specific parameters for the ETL pipeline (batch sizes, timeouts).

### `/src/team_performance/dashboard`
*   **`app.py`**: The main UI router. Handles multi-page navigation.
*   **`filters/`**: Shared sidebar logic and data filtering functions.
*   **`loaders/`**: Responsible for reading Parquet files from the Gold layer. Includes schema validation.
*   **`logic/`**: UI-specific display logic (ranking, chart preparation).
*   **`views/`**: Individual dashboard screens (Heatmaps, Leaderboards, Overviews).

### `/src/team_performance/engine`
*   **`orchestrator.py`**: The core "brain" of the ETL. It coordinates between raw extraction and final merging.
*   **`processors/`**: Specialized modules for different data types.
    *   **`wpi_compute.py`**: The official mathematical formula for WPI calculation.
    *   **`fix_data.py`**: Fixes timeline overlaps and sequence errors in raw logs.
    *   **`consolidator.py`**: Merges DB, HR, and PSA data into one wide table.

### `/src/team_performance/extraction`
*   **`db.py`**: Handles SQLAlchemy connections and raw SQL execution.
*   **`queries/`**: Contains raw `.sql` files for optimized database pulls.

### `/var` (The Data Warehouse)
*   **`/raw/batches/`**: Stores daily DB extractions organized by date (e.g., `20260315/`).
*   **`/raw/monthly_uploads/`**: Stores files uploaded via the "Data Upload" tab.
*   **`/output/`**: The target for all final Parquet files. This is where the dashboard reads from.

---

## Important File Responsibilities

| File | Purpose | Main Consumer |
| :--- | :--- | :--- |
| `cli.py` | Command-line interface for the Engine. | Jenkins / DevOps |
| `app.py` | Router for the Streamlit dashboard. | End Users |
| `orchestrator.py` | Manages the ETL state and sequence. | `cli.py` / `data_upload.py` |
| `config.yaml` | Controls all environment settings. | Entire Project |
| `wpi_compute.py` | Centralized WPI logic. | Engine Processors |
| `file_utils.py` | Locates Parquet files in the Gold layer. | Dashboard Sidebars |
