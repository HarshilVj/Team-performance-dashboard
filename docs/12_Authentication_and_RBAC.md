# 12. Authentication and Role-Based Access Control (RBAC)

The Team Performance Dashboard implements an enterprise-grade security architecture designed to authenticate user identities securely, manage session lifecycles, and enforce fine-grained access policies across all analytical views and data management operations.

## 1. Architectural Topology

Authentication and Authorization are driven by a centralized SQLite security schema (`var/auth.db`) managed via a dedicated authorization module (`src/team_performance/auth/`). This entirely decouples security assertions from raw analytical datasets stored in Parquet data lakes.

```mermaid
graph TD
    subgraph Streamlit Interface
        App[app.py Request Gateway]
        Login[Login Presentation View]
        Side[Sidebar Identity Context]
        View[Protected Feature Views]
    end

    subgraph Security Engine Layer
        Sess[session_manager.py]
        Perm[permissions.py RBAC Gate]
        Audit[Audit Logger hook]
    end

    subgraph Relational State Schema
        AuthDB[(Auth Source: var/auth.db)]
        AuthDB --> UsersTable[users]
        AuthDB --> RolesTable[roles]
        AuthDB --> AuditTable[audit_logs]
    end

    App -->|Check Token Session| Sess
    Sess -->|Query Identity & Salts| UsersTable
    Sess -->|Set Active Token| Side
    
    App -->|Unauthorized Request| Login
    Login -->|Verify Password Hash| Sess
    
    App -->|Authorized Navigation| View
    View -->|Verify Role Wrapper `@requires_role`| Perm
    Perm -->|Query Clearance Level| RolesTable
    
    Perm -->|Emit Activity Event| Audit
    Audit -->|Store Security Footprint| AuditTable

    classDef interface fill:#1e1e2f,stroke:#ff4b4b,stroke-width:2px,color:#fff;
    classDef security fill:#1b2a47,stroke:#00e676,stroke-width:2px,color:#fff;
    classDef schema fill:#262730,stroke:#2e9afe,stroke-width:2px,color:#fff;

    class App,Login,Side,View interface;
    class Sess,Perm,Audit security;
    class AuthDB,UsersTable,RolesTable,AuditTable schema;
```

---

## 2. Authentication Lifecycle

### Password Security & Hashing
User passwords are never stored in plain text. The application enforces secure authentication patterns using cryptographic salt injection paired with standard hash algorithms.
*   **Verification**: At login, the provided text string is combined with the target user's persistent database salt value and evaluated against their pre-calculated password signature hash.

### Session Management
Once authenticated, identity parameters are injected directly into localized session dictionaries (`st.session_state`).
*   **Context Exposure**: The application layout automatically draws user details (Username and Role Name) to construct an authenticated control sidebar.
*   **Timeout Safety**: To prevent session hijacking on shared workstations, the engine actively enforces configurable inactivity thresholds. If an operator leaves their browser tab idle past the designated limit, the session drops instantly, redirecting the layout back to the login gateway.

---

## 3. Role-Based Access Control (RBAC) Hierarchy

The dashboard implements a strict clearance model where permissions operate on a progressive hierarchy mapped via `permissions.py`. Higher indexed roles automatically inherit the operational privileges of all preceding tiers.

| Role Signature | Numeric Hierarchy Level | Target Persona | Granted Component Permissions |
| :--- | :--- | :--- | :--- |
| **`Viewer`** | **Level 1** | Standard Executives | Read-only access to compiled charts, overview leaderboards, and basic analytics. |
| **`Analyst`** | **Level 2** | Operations Staff | Basic view access + capable of interacting with standard pipeline queries. |
| **`Admin`** | **Level 3** | System Administrators | Access to the **Data Upload** workspace, execution queue controls, and user administration views. |
| **`Developer`** | **Level 4** | Platform Engineers | Complete superuser clearance across all configuration components and physical log directories. |

### Component Protection Directives
To protect core visualization logic securely, engineering patterns use simple decorators to wrap target UI components:

```python
from team_performance.auth.permissions import requires_role

# Gated access wrapper blocks rendering if active user level falls below required mapping
@requires_role("Admin")
def render_data_upload():
    st.title("Data Ingestion Pipeline Workspace")
    # Native execution trigger logic follows...
```
If an unprivileged user (e.g., a **Viewer**) attempts to invoke an administrative route directly, the decorator automatically interrupts layout execution, drawing a distinct visual access denial banner.

---

## 4. Multi-Tenant Auditing Infrastructure

To meet enterprise compliance rules, critical operational state transitions emit immutable tracking footprints straight into the `audit_logs` database table.

### Monitored Event Triggers
*   **Authentication Success / Failure**: Tracks failed login attempts to flag brute-force vulnerabilities.
*   **Pipeline Task Triggers**: Records the exact user identifier and timestamps associated with initiating long-running parallel compute jobs.
*   **Administrative Lock Clears**: Logs emergency task override overrides to maintain granular accountability.

```sql
-- Security Footprint Logging Table
CREATE TABLE audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id VARCHAR(64) NOT NULL,
    action VARCHAR(64) NOT NULL,
    details TEXT NOT NULL,
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```
