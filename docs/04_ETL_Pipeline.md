# 04. ETL Pipeline Documentation

The ETL (Extract, Transform, Load) pipeline is the backbone of the project. It transforms raw database logs and manual CSVs into a high-performance analytical dataset.

## 1. Extraction Phase (Bronze Layer)

### Database Extraction (Automated)
*   **Sources**: PostgreSQL tables (`status_logs`, `vehicle_trips`, `state_operations_audits`, etc.).
*   **Logic**: Uses optimized SQL queries located in `src/team_performance/extraction/queries/`.
*   **Batching**: Data is extracted daily. Each day is saved in its own folder under `var/raw/batches/YYYYMMDD/`.
*   **Idempotency**: If a folder for a specific day already exists, the engine skips it (unless `--force-extract` is used), saving time and database resources.

### Manual Uploads (Human-Triggered)
*   **Sources**: HR `Employee_info.csv`, `Attendance_Report.csv`, and `PSA_Report.csv`.
*   **Upload Flow**: Files are uploaded via the "Data Upload" tab in the dashboard.
*   **Storage**: Uploads are saved to `var/raw/monthly_uploads/YYYY-MM/` with original filenames.

## 2. Transformation Phase (Silver Layer)

### Cleaning & Normalization
*   **Time Normalization**: The `fix_data.py` processor identifies overlapping timestamps in status logs and fixes them to ensure total engaged time is accurate.
*   **Categorization**: Employees are classified into **OT** (Overtime) and **REGULAR** based on their shift timings (defined in `sql_equivalent.py`).
*   **Tenure Classification**: Logic calculates tenure bands (e.g., `< 60 Days` vs. `>= 60 Days`) based on join dates in the Employee Info file.

### Aggregation & Scoring
*   **Engagement Bucketing**: Actions and Trips are grouped into 10-second duration buckets (0-10s, 10-20s, etc.).
*   **WPI Calculation**: The Engine calculates the Work Performance Index (WPI) for every employee-shift combination.
*   **Merging**: All sources are joined on `aduserid` (or `empid`) to create a unified "Wide Table."

## 3. Loading Phase (Gold Layer)

### Parquet Generation
*   **Target**: The final output is saved as a **Parquet file** in `var/output/`.
*   **Format**: `final(Month-Year).parquet` (e.g., `final(Mar-2026).parquet`).
*   **Schema Enforcement**: Before saving, the `validate_schema` utility ensures all required columns for the dashboard exist.

## 4. Pipeline Orchestration Flow
```mermaid
sequenceDiagram
    participant User
    participant Jenkins
    participant CLI
    participant Orch
    participant DB
    participant Gold

    Jenkins->>CLI: Daily extract-yesterday
    CLI->>DB: Pull Logs
    DB-->>Orch: Raw Batch
    Orch->>User: Waiting for Monthly CSVs

    User->>Orch: Upload HR/PSA CSVs
    User->>Orch: Click "Execute Engine"
    Orch->>Orch: Process & Merge All Days
    Orch->>Gold: Save final(Month).parquet
    Gold-->>User: Dashboard Refreshed
```

## 5. Performance Optimizations
*   **Parquet over CSV**: Reduces file size by 70% and increases dashboard loading speed by 5x.
*   **Caching**: Daily database batches are cached locally to avoid re-querying the database during the monthly run.
*   **Vectorized Processing**: Transformations use NumPy/Pandas vectorized operations instead of row-by-row loops.
