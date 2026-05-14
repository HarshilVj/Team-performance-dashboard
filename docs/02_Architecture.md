# 02. System Architecture

## Overall System Design
The system is split into two primary domains: the **ETL Engine** and the **Analytical Dashboard**. These communicate through a shared filesystem structured on the Medallion Architecture principles.

### Architecture Diagram
```mermaid
graph TD
    subgraph External Sources
        DB[(PostgreSQL)]
        HR[Manual HR CSVs]
        PSA[Manual PSA CSVs]
    end

    subgraph ETL Engine
        CLI[team_performance.cli] --> ORCH[Orchestrator]
        ORCH --> EXT[DB Extractor]
        ORCH --> PROC[Processors]
        EXT --> BRONZE[(Bronze: var/raw/batches)]
        PROC --> GOLD[(Gold: var/output/*.parquet)]
    end

    subgraph Dashboard UI
        GOLD --> LOAD[Data Loader]
        LOAD --> VIEW[Streamlit Views]
        VIEW --> CHART[Plotly Visuals]
    end

    HR --> DATA_UPLOAD[UI Data Upload]
    PSA --> DATA_UPLOAD
    DATA_UPLOAD --> BRONZE
```

## Component Breakdown

### 1. ETL Engine (Backend)
The Engine is a headless CLI application responsible for data movement and transformation. It is designed to be idempotent—running the same command twice will not create duplicate data.
*   **Daily Extraction**: Triggered by Jenkins at 2 AM. It pulls "yesterday's" logs from PostgreSQL and saves them as raw batches.
*   **Monthly Consolidation**: Triggered by the user via the Dashboard. It merges 30 days of DB logs with the uploaded HR/PSA files.

### 2. Analytical Dashboard (Frontend)
A "thin" visualization layer built with Streamlit.
*   **Constraint**: The Dashboard performs **zero** heavy math. It only filters and renders pre-calculated data from the Gold Parquet files.
*   **State Management**: Uses Streamlit session state to manage filters and navigation.

### 3. Data Flow (Medallion Layers)
*   **Bronze Layer**: Raw, immutable data stored in `var/raw`. Includes daily DB batches and timestamped monthly uploads.
*   **Silver Layer**: Intermediate data processing (normalization, time-fixing, WPI scoring) handled by `src/team_performance/engine/processors`.
*   **Gold Layer**: Highly optimized Parquet files in `var/output`. These files are pre-indexed by `employee_name` and `shift_type`.

## Database Interaction
The system uses **read-only** access to the production PostgreSQL database. It extracts raw tables like `status_logs` and `vehicle_trips` into local CSV/Parquet batches to minimize DB load and ensure the dashboard remains fast even if the database is under heavy load.

## Automation Flow
1. **2:00 AM (Daily)**: Jenkins runs the CLI to extract the previous day's database logs.
2. **Monthly (10th-15th)**: User uploads CSVs via the UI.
3. **Monthly (User Trigger)**: User clicks "Execute Engine". The Engine merges all daily batches and the new CSVs into a final Gold Parquet file.
