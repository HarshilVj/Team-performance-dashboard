# 06. Database Documentation

The project uses PostgreSQL as its primary source of operational data. It operates in a **read-only** mode to ensure zero impact on production operations.

## Database Connection
Connections are managed via **SQLAlchemy** and the **Psycopg2** driver.
*   **Credentials**: Loaded from environment variables (`DB_HOST`, `DB_USER`, `DB_PASS`, etc.).
*   **Pooling**: Standard SQLAlchemy engine pooling is used.

## Source Tables
The Engine extracts data from the following key tables:

| Table Name | Description | Key Columns Used |
| :--- | :--- | :--- |
| `status_logs` | Real-time logs of ticket status changes. | `trip_id`, `aduserid`, `status`, `addtime` |
| `vehicle_trips` | Metadata about each trip/assignment. | `id`, `start_time`, `end_time` |
| `state_operations_audits` | Detailed audit trail of employee actions. | `aduserid`, `action_time`, `action_type` |
| `admin` | Employee metadata. | `id`, `employeename` |
| `vt_states` | Vehicle-specific state data. | `vehicle_trip_id`, `state_id` |

## Extraction Queries
All extraction logic is decoupled from the Python code and stored as raw SQL files in:
`src/team_performance/extraction/queries/`
*   **Optimization**: Queries use specific `WHERE` clauses for `action_time` or `addtime` to ensure only the requested date range is pulled.
*   **Joins**: Most joins are performed in Python after extraction to reduce complex query execution time on the production DB.

## Data Schema (Final Output)
The final Gold Parquet file (`var/output/*.parquet`) has the following flattened schema:

| Column | Type | Description |
| :--- | :--- | :--- |
| `employee_name` | string | Normalized employee name. |
| `shift_type` | string | "OT" or "REGULAR". |
| `total_ticket_resolve_count` | integer | Total actions completed. |
| `engage_time_seconds` | float | Total time spent in "Engaged" status. |
| `WPI` | float | Final calculated 0-100 score. |
| `Productive_Percentage` | float | Engage Time / Shift Time. |
| `threshold_tenure_days` | string | "< 60 Days" or ">= 60 Days". |
| `engage_under_5s`, etc. | integer | Ticket counts for engagement buckets. |

## Entity Relationship (Conceptual)
```mermaid
erDiagram
    ADMIN ||--o{ STATUS_LOGS : performs
    VEHICLE_TRIPS ||--o{ STATUS_LOGS : associated_with
    VEHICLE_TRIPS ||--o{ VT_STATES : contains
    ADMIN ||--o{ STATE_OPERATIONS_AUDITS : logs
```
