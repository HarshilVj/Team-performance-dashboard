# 09. Troubleshooting Guide

This guide covers common issues and their resolutions.

## 1. Dashboard Issues

### Symptom: Dashboard is completely blank
*   **Cause**: The Streamlit file watcher is thrashing on the `.venv` or `var` folders.
*   **Fix**: Verify that `.streamlit/config.toml` has `folderWatchBlacklist` correctly configured and `fileWatcherType = "none"`.
*   **Cause**: `numpy` or `pyarrow` compatibility issues.
*   **Fix**: Re-install dependencies using `pip install -r requirements.txt`.

### Symptom: "No processed data found" Message
*   **Cause**: No `.parquet` files exist in `var/output/`.
*   **Fix**: Go to the **Data Upload** tab and verify the "Files found in output" list. If empty, you must run the Engine (either via the UI or CLI).

### Symptom: WPI Rankings look wrong
*   **Cause**: The user is viewing "OT" or "Regular" instead of "Total".
*   **Fix**: Check the sidebar filter. Note that WPI categories (Top/Core) are recalculated based on the *currently filtered* view.

## 2. Engine & Pipeline Issues

### Symptom: Database Extraction Fails
*   **Cause**: Incorrect credentials in `.env` or network firewall.
*   **Fix**: Run `python -m team_performance.cli inspect` to verify paths, and test the connection using a database client (like DBeaver or psql).
*   **Cause**: Source table schema changed in the production database.
*   **Fix**: Update the `.sql` files in `src/team_performance/extraction/queries/`.

### Symptom: Engine Run Fails with "Memory Error"
*   **Cause**: Trying to process too many days at once with low RAM.
*   **Fix**: The Engine is designed for batch processing, but if memory is low, ensure no other heavy processes are running. Each daily batch is saved to disk precisely to avoid keeping 30 days of raw logs in RAM.

### Symptom: "Column not found" during CSV Upload
*   **Cause**: The manual HR/PSA CSV file has changed headers.
*   **Fix**: Open `src/team_performance/engine/loaders/base.py` (or specific processors) and update the expected column mapping.

## 3. Log Analysis
All errors are logged to the console and to the following location:
`var/logs/` (if configured in `config.yaml`)

Look for "ERROR" or "CRITICAL" levels in the output:
```text
ERROR:team_performance.engine.orchestrator: Failed to process 2026-03-15: Missing batch file.
```
This usually indicates that the daily extraction job for that specific date failed or was skipped.
