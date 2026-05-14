# 01. Project Overview

## Project Purpose
The **Team Performance Dashboard (Official)** is a high-performance, enterprise-grade analytical tool designed to monitor, analyze, and optimize employee productivity across multiple operational teams (VSC, Stamping, and Sites). It provides a unified interface for managers and stakeholders to visualize performance metrics derived from complex database logs and manual HR/Operational reports.

## Business Problem Solved
Previously, tracking performance involved manual extraction of database logs, complex spreadsheet calculations, and fragmented data sources. This process was error-prone, slow, and often resulted in "blackout" crashes during peak reporting periods. This solution automates the end-to-end pipeline—from daily database pulls to monthly curated reports—ensuring a single, stable "Source of Truth" for productivity metrics.

## Main Goals
1. **Automation**: Eliminate manual database querying via a scheduled nightly ETL pipeline.
2. **Performance**: Move from slow CSV-based processing to high-speed Parquet-based analytics.
3. **Decoupling**: Separate heavy data processing (Engine) from the visualization layer (Dashboard) to prevent UI crashes.
4. **Accuracy**: Implement standardized WPI (Work Performance Index) logic across all teams.

## Key Features
*   **Executive Overview**: High-level KPIs and monthly trends.
*   **Engagement Heatmaps**: Visual distribution of work across 10-second duration buckets.
*   **WPI Leaderboards**: Percentile-based ranking of top performers and employees needing attention.
*   **70% Threshold Intelligence**: Analysis of "Deep Work" vs. "High Volume" tasks.
*   **Administrative Uploads**: Secure UI for uploading monthly HR/Ops CSVs.
*   **Automated Engine**: Headless CLI for scheduled daily database extractions.
*   **Enterprise Security**: Centralized SQLite authentication tracking identity tokens and role-based access control gates (`Viewer` < `Analyst` < `Admin` < `Developer`).

## High-Level Architecture (Medallion)
The project follows a **Medallion Architecture** to ensure data quality:
*   **Bronze (Raw)**: Raw database batches and manual CSV uploads.
*   **Silver (Processed)**: Data normalized, cleaned, and merged by the Engine.
*   **Gold (Curated)**: Optimized Parquet files containing final pre-calculated metrics.

## Technology Stack
*   **Core**: Python 3.11+
*   **Frontend**: Streamlit
*   **Data Processing**: Pandas, NumPy, PyArrow
*   **Database**: PostgreSQL (Source Lakes) & SQLite (Central Auth & State Broker)
*   **Visualization**: Plotly Graph Objects
*   **Automation**: Jenkins (CI/CD and Daily Cron)
*   **Deployment**: Docker
*   **Security Framework**: Native Role-Based Access Control (RBAC) with cryptographic session verification.
