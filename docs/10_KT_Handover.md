# 10. KT Handover Notes

These notes are intended for the incoming developer or maintainer of the **Team Performance Dashboard**.

## 1. Critical Modules to Guard
*   **`src/team_performance/engine/processors/wpi_compute.py`**: This is the most sensitive file. Any change here will affect WPI rankings across the whole history. Never change the formula without executive approval.
*   **`src/team_performance/dashboard/loaders/load_data.py`**: This handles all UI data ingestion. If this file breaks, the entire dashboard blackouts.
*   **`Jenkinsfile`**: This manages the daily "heartbeat" of the project. If the cron trigger fails, the dashboard will fall behind by one day.

## 2. Common Maintenance Tasks
*   **Adding a New Team**: 
    1. Update the `team_names` list in `config/config.yaml`.
    2. Ensure the source database queries correctly filter for this new team.
*   **Updating Thresholds**:
    1. If the 70% threshold logic changes (e.g., from 10s to 15s), update the constant in `src/team_performance/dashboard/logic/threshold_70.py`.
*   **Dependency Management**: 
    1. If adding a new library (e.g., a new chart type), update both `pyproject.toml` and `requirements.txt`.

## 3. Operations Checklist (Monthly)
1. **Verify Daily Batches**: Ensure `var/raw/batches/` has folders for every day of the previous month.
2. **Collect CSVs**: Download the HR Employee Info, Attendance, and PSA reports.
3. **Upload via UI**: Go to the **Data Upload** tab and upload all 3 files for the target month.
4. **Trigger Engine**: Click "Execute Engine". Wait for the progress bar to reach 100%.
5. **Validation**: Check the "Executive Overview" to see if the Total Ticket count matches expected operational reports.

## 4. Key Dependencies to Monitor
*   **`pyarrow`**: Crucial for Parquet speed. Ensure the server has a compatible version for the OS.
*   **`streamlit`**: Major version updates (e.g., from 1.x to 2.x) may break the custom CSS or sidebar layout. Always test in a staging environment.

## 5. Deployment Recommendation
Always deploy using **Docker** if possible. It encapsulates all dependency and path issues, making the handover to DevOps much smoother. Ensure the `var` volume is mounted; otherwise, you will lose all uploaded data and generated reports when the container restarts.
