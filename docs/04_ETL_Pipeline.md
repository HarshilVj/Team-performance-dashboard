# 04. ETL Pipeline Documentation

The ETL (Extract, Transform, Load) pipeline converts raw relational database chunks and offline manual files into highly scalable, pre-indexed columnar datasets.

## 1. Extraction Phase (Bronze Layer)

### Database Extraction (Thread-Safe Isolation)
*   **Sources**: Production PostgreSQL tables (`status_logs`, `vehicle_trips`, `state_operations_audits`, etc.).
*   **Safe Local Transactions**: To prevent hard OS-level file handle interruptions on Windows OS (`WinError 32`), extracted partitions leverage atomic cross-platform replacements (`shutil.move`) coupled with localized unlinking fallback structures.
*   **Batching Strategies**: Daily chunks are saved to isolated directories under `var/raw/batches/YYYYMMDD/`.

### Manual Ingestion (Human-Triggered)
*   **Sources**: HR files (`Employee_info.csv`, `Attendance_Report.csv`) and PSA telemetry logs (`PSA_Report.csv`).
*   **Storage Routing**: Upload targets live securely under `var/raw/monthly_uploads/YYYY-MM/`.

## 2. Transformation Phase (Silver Layer)

### Cleaning & Normalization
*   **Time Boundary Deduplication**: `fix_data.py` resolves overlapping engagement windows dynamically to guarantee absolute timing precision.
*   **Shift Categorization**: Classifies multi-shift operational assignments natively.

## 3. Loading Phase (Gold Layer)

### Premium Columnar Lake Export
*   **Target Format**: Exports unified metrics directly to Parquet layout format (`var/output/final(Month-Year).parquet`).
*   **Telemetry Registration**: Once final data blocks successfully commit to persistent disk partitions, the compute core automatically commits atomic release logic (`release_db_lock`) straight to the global tracking databases.

## 4. Decoupled Pipeline Orchestration Flow

The pipeline implements an enterprise-grade detached computing topology ensuring maximum resilience against Web Server UI disconnection events.

```mermaid
sequenceDiagram
    autonumber
    actor UserA as Launcher (User A)
    actor UserB as Concurrent Observer (User B)
    participant UI as Streamlit Client Engine
    participant DB as Auth Database Status Registry
    participant Subproc as Detached OS Worker Thread
    participant Sink as Physical Log Sink (engine_tail.log)

    UserA->>UI: Clicks "Execute Engine"
    UI->>DB: Attempt atomic singleton allocation (`acquire_db_lock`)
    DB-->>UI: Returns true (Lock Claimed)
    UI->>Subproc: Spawn detached OS process without IO captures
    UI->>DB: Register runtime PID straight to lock table
    UI->>UI: Auto-reload UI page context (`st.rerun()`)
    
    %% Background Compute Process Stream
    loop Autonomous Telemetry Loop
        Subproc->>Sink: Stream raw processing stdout strings
        Subproc->>DB: Update completion percentage & processing phase notes
    end
    
    %% Concurrent User Interaction
    UserB->>UI: Loads page URL midway
    UI->>DB: Query global status (`get_active_job_status`)
    DB-->>UI: Return running details
    UI->>Sink: Dynamically read tail logs (`_tail`)
    UI-->>UserB: Render live tracking frame & disable buttons gracefully
    
    %% Successful Completion
    Subproc->>DB: Commit absolute completion (`release_db_lock`)
    Note over Subproc: Process terminates securely.
    UI->>DB: Poll status (Lock released)
    UI-->>UserA: Rerender main operational dashboard screen
```

## 5. Architectural Resiliency & Self-Healing
*   **Zero UI Process Blocking**: The standalone subprocess is routed entirely to non-blocking system file sinks (`var/log/engine_tail.log`). The primary Streamlit event loop is never tasked with heavy IO stream processing, entirely preventing Tornado WebSocket timeouts.
*   **Browser Agnostic Computing**: Operator client applications can be safely reloaded, put to sleep, or disconnected without disrupting the running execution pipeline.
