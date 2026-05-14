# 10. KT Handover Notes

These notes are intended for the incoming developer or maintainer of the **Team Performance Dashboard**.

## 1. Critical Modules to Guard
*   **`src/team_performance/engine/processors/wpi_compute.py`**: This is the most sensitive file. Any change here will affect WPI rankings across the whole history. Never change the formula without executive approval.
*   **`src/team_performance/dashboard/loaders/load_data.py`**: This handles all UI data ingestion. If this file breaks, the entire dashboard blackouts.
*   **`src/team_performance/auth/`**: The core security module containing `session_manager.py` and `permissions.py`. Controls the multi-tier role verification hierarchy. Never expose password salt sequences or alter role mapping levels without administrative peer review.
*   **`Jenkinsfile`**: This manages the daily "heartbeat" of the project. If the cron trigger fails, the dashboard will fall behind by one day.

## 2. Common Maintenance Tasks
*   **Adding a New Team**: 
    1. Update the `team_names` list in `config/config.yaml`.
    2. Ensure the source database queries correctly filter for this new team.
*   **Managing User Clearances**:
    1. Operators utilize the **User Management** administrative console inside the live dashboard UI to provision access keys, reset passwords, and elevate permission clearance levels dynamically.
*   **Updating Thresholds**:
    1. If the 70% threshold logic changes (e.g., from 10s to 15s), update the constant in `src/team_performance/dashboard/logic/threshold_70.py`.
*   **Dependency Management**: 
    1. If adding a new library (e.g., a new chart type), update both `pyproject.toml` and `requirements.txt`.

## 3. Operations Checklist (Monthly)
1. **Verify Daily Batches**: Ensure `var/raw/batches/` has folders for every day of the previous month.
2. **Collect CSVs**: Download the HR Employee Info, Attendance, and PSA reports.
3. **Upload via UI**: Authenticate as an **Admin** operator, go to the **Data Upload** tab, and upload all 3 files for the target month.
4. **Trigger Engine**: Click "Execute Engine". Streamlit launches an autonomous detached process worker sinking trailing output securely to `var/log/engine_tail.log`. The interface tracks progress via the central SQLite lock state registry.
5. **Validation**: Check the "Executive Overview" to see if the Total Ticket count matches expected operational reports.

## 4. Key Dependencies to Monitor
*   **`pyarrow`**: Crucial for Parquet speed. Ensure the server has a compatible version for the OS.
*   **`streamlit`**: Major version updates (e.g., from 1.x to 2.x) may break the custom CSS or sidebar layout. Always test in a staging environment.

## 5. Deployment Recommendation
Always deploy using **Docker** if possible. It encapsulates all dependency and path issues, making the handover to DevOps much smoother. Ensure both the `var/output` lake volumes and the `var/auth.db` authentication repository files are persistently mounted; otherwise, you will lose generated analytics and registered user credentials when the container restarts.
