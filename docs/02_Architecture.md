# 02. System Architecture

## Overall System Design
The system is architected to guarantee absolute computing isolation between the **Analytical Dashboard UI** and the heavy computational **ETL Engine**. This decoupling leverages an asynchronous task orchestration architecture integrated with Medallion data engineering patterns and centralized SQLite-backed state registries.

### High-Fidelity Architecture Topology
```mermaid
graph TD
    subgraph External Sources
        DB[(PostgreSQL Source Lakes)]
        HR[Manual HR Uploads CSVs]
        PSA[Manual PSA Uploads CSVs]
    end

    subgraph Orchestration & State Broker layer
        AuthDB[(Central Auth & State Broker: var/auth.db)]
        AuthDB -->|Tracks Job Signatures| etl_jobs
        AuthDB -->|Atomic Singleton Reservation| execution_lock
        AuthDB -->|Durable Stream Event Sinking| engine_tail_log
    end

    subgraph Isolated OS Compute Layer Worker Thread
        CLI[team_performance.cli Process Core]
        ORCH[Pipeline Orchestrator]
        CLI --> ORCH
        ORCH --> EXT[DB SQL IO Extractors]
        ORCH --> PROC[Pandas Vectorized Processors]
    end

    subgraph Target Data Storage Medallion Lakes
        BRONZE[(Bronze: var/raw/batches)]
        GOLD[(Gold Output: var/output/*.parquet)]
    end

    subgraph Reactive Presentation UI Client
        LOAD[Durable Caching Loaders]
        VIEW[Streamlit Web Views]
        CHART[Plotly Premium Visuals]
        LOAD --> VIEW --> CHART
    end

    %% State flow routing links
    HR --> DATA_UPLOAD[Streamlit UI Handler]
    PSA --> DATA_UPLOAD
    DATA_UPLOAD -- 1. Reserve Lock Atomically --> AuthDB
    DATA_UPLOAD -- 2. Detach Worker Thread --> CLI
    DATA_UPLOAD -- 3. Reactive UI State Polling --> AuthDB
    
    EXT --> BRONZE
    PROC --> GOLD
    GOLD --> LOAD

    classDef presentation fill:#1e1e2f,stroke:#ff4b4b,stroke-width:2px,color:#fff;
    classDef broker fill:#262730,stroke:#2e9afe,stroke-width:2px,color:#fff;
    classDef compute fill:#1b2a47,stroke:#00e676,stroke-width:2px,color:#fff;
    classDef storage fill:#3f1d3c,stroke:#e0a800,stroke-width:2px,color:#fff;

    class DATA_UPLOAD,LOAD,VIEW,CHART presentation;
    class AuthDB broker;
    class CLI,ORCH,EXT,PROC compute;
    class BRONZE,GOLD storage;
```

## Component Breakdown

### 1. The Isolated ETL Engine (Compute Backend)
The compute pipeline executes entirely independent of the Streamlit web server context via detached worker subprocess instantiation.
*   **Fire-and-Forget Architecture**: When a user clicks **Execute Engine**, the frontend merely issues a background system task with detached properties (`creationflags=0x00000008` on Windows), routing IO pipes straight to physical file targets (`var/log/engine_tail.log`). The operator is completely immune to page reloads, network timeouts, or accidental web browser closures.
*   **Database-Driven State Broker**: Telemetry percentage metrics, phase step descriptions, and operational failure signatures are logged autonomously by the sub-process straight into `auth.db` transaction databases.

### 2. Analytical Dashboard (Reactive Client)
A modern, thin client layer engineered for enterprise concurrency.
*   **Zero Compute Constraint**: The Streamlit interface performs **no data modeling logic**. It merely retrieves pre-processed Gold Parquet chunks asynchronously.
*   **Multi-Tenant Immunity**: If several concurrent analysts access the site during an active data generation cycle, the UI simply polls the shared database state registry every 2 seconds, surfacing an informative progress box while gracefully disabling execution override triggers.

### 3. Data Flow (Medallion Storage Layers)
*   **Bronze Layer**: Raw database records extracted via custom cross-platform file replacement handlers (`shutil.move` + graceful OS unlinking) to ensure thread-safe extraction.
*   **Silver Layer**: Time boundary normalization, shift classifications, and WPI scoring models.
*   **Gold Layer**: Highly compressed Columnar Parquet shards optimized for micro-second Streamlit dashboard layouts.

## Enterprise Concurrency & Self-Healing Resiliency
The architecture is inherently bulletproof against hardware crashes or client teardowns:
*   **Orphaned Lock Self-Healing**: Whenever the UI inspects active execution status, it performs raw operating system PID verification (`os.kill(pid, 0)`). If a server shutdown abruptly ends a background task without updating the database, the framework automatically purges the stale registry record natively.
*   **Cross-Platform File Lock Handling**: Mitigates Windows `PermissionError [WinError 32]` lock handlers during high-frequency DB queries via safe transactional moves.
