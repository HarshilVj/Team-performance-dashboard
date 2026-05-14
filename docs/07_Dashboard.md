# 07. Dashboard Documentation

The dashboard is the primary interface for users to interact with the performance data. It is built using **Streamlit** and optimized for dark mode.

## 1. UI Flow & Navigation
The dashboard uses a multi-page structure managed by a central radio button in `app.py`.

### Dashboard Sections
1. **Executive Overview**: High-level summary of team performance.
2. **Engagement Distribution**: Histograms showing how work is spread across the team.
3. **70% Threshold Intelligence**: Deep dive into task complexity vs. volume.
4. **Engagement Heatmap**: Visual map of work duration buckets (Actions or Trips).
5. **WPI Leaderboards**: Detailed employee-level rankings.
6. **Capacity & Utilization**: Analysis of work hours vs. potential.
7. **Monthly Comparison**: Side-by-side analysis of multiple months.
8. **Data Upload**: Administrative screen for monthly CSV ingestion.

## 2. Filters & State
The **Sidebar** (`src/team_performance/dashboard/filters/sidebar.py`) controls the data context for all views.
*   **Team Selection**: Switch between VSC/Stamping and Sites teams.
*   **Month Selection**: Loads the corresponding Parquet file from the Gold layer.
*   **Global Filters**:
    *   Shift Type (OT / Regular / Total)
    *   Experience Band (< 60 Days / >= 60 Days)
    *   Employee Search (Multiselect)
    *   Hide Low Volume Toggle (< 10 tickets)

## 3. Data Loading Strategy
The dashboard uses `@st.cache_data` to ensure that switching between tabs is near-instantaneous.
*   **Source**: Only reads from `var/output/*.parquet`.
*   **Black Screen Prevention**: All heavy logic is handled by the Engine. The Dashboard only performs simple Pandas filtering (`df[df['col'] == 'val']`).
*   **Error Handling**: If a Parquet file is missing, the dashboard redirects the user to the "Data Upload" section with a helpful warning message.

## 4. Visualizations
The dashboard uses **Plotly Graph Objects** for highly interactive charts.
*   **Heatmaps**: Uses `go.Heatmap` with a `YlOrRd` colorscale.
*   **Leaderboards**: Uses `st.dataframe` with `st.column_config` for progress bars and color-coded categories.
*   **AI Insights**: Integrates with the **Gemini API** via the sidebar button to generate a summary of the current filtered dataset.

## 5. Performance Optimizations
*   **Headless Execution**: Streamlit is configured in `config.toml` to disable the file watcher for folders like `.venv` and `var` to prevent frontend thrashing.
*   **Vectorized Filtering**: Uses Pandas indexing for sub-second filter updates.
*   **Schema Validation**: The loader checks for required columns on every load to prevent "Column Not Found" errors.
