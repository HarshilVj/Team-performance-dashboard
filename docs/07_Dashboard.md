# 07. Dashboard Documentation

The dashboard serves as a highly scalable presentation layer. Built natively on **Streamlit**, it functions as a reactive client driven by decoupled background processing architectures.

## 1. Multi-Tenant Architecture & State Polling

### Asynchronous Execution Tracking
Unlike traditional basic tools that tie heavy backend workloads directly to browser request loading handlers, this system leverages complete process isolation.
*   **Decoupled Launch Controls**: Pressing **Execute Engine** inside the **Data Upload** tab offloads work entirely to independent operating system worker threads.
*   **Autonomous Monitoring Layouts**: If an active compute extraction is detected via the SQLite registry tables (`auth.db`), the dashboard interface automatically overrides standard upload readiness warnings. It displays a dedicated real-time progression tracker accompanied by collapsible preview boxes that dynamically stream tail execution logs (`var/log/engine_tail.log`).
*   **Non-Blocking UI Reload Loops**: During active compute sequences, the UI layer securely triggers an automatic visual frame update (`st.rerun()`) every 2 seconds, maintaining smooth user status transparency without freezing active WebSockets.

## 2. Authentication & Access Management (RBAC)

The dashboard integrates robust identity validation frameworks controlled directly via relational schema validation gates:
*   **Identity Routing Gate**: Incoming web sessions automatically authenticate via session token managers. Unauthenticated sessions are securely re-routed to a custom sleek Login screen.
*   **Role Hierarchy Enforcement**: Features use native `@requires_role` validation directives mapping exact hierarchical clearances (`Viewer` < `Analyst` < `Admin` < `Developer`).
*   **Administrative Management Consoles**: Specific views like user account creation, password resets, and operational lock overrides are dynamically surface-filtered based on active user context properties.

## 3. UI Flow & Navigation Layer
The application maintains absolute visual consistency managed through unified layout wrappers inside `app.py`.

### Core Functional Views
1. **Executive Overview**: High-level key performance metrics summaries.
2. **Engagement Distribution**: Granular volume spread analyses.
3. **70% Threshold Intelligence**: Task complexity correlation mapping.
4. **Engagement Heatmap**: Micro-action time duration plotting grids.
5. **WPI Leaderboards**: Weighted performance scoring metrics.
6. **Capacity & Utilization**: Available worker resource allocations.
7. **Monthly Comparison**: Parallel side-by-side performance trend tracking.
8. **Data Upload**: Multi-tenant protected offline source upload interfaces.

## 4. Visualizations & Loading Strategies
*   **Instantaneous Tab Navigations**: Heavily leverages optimized `@st.cache_data` structures targeting verified Gold Parquet shards (`var/output/*.parquet`).
*   **Premium Visual Frameworks**: Utilizes dynamic Plotly interactive elements embedded with custom high-contrast visual palettes.
*   **Zero-Compute Interface Rules**: Frontends perform absolutely zero mathematical logic pipelines, guaranteeing zero screen rendering crash behavior.
