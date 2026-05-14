# 05. Business Rules Documentation

This section documents the critical logic, formulas, and classification rules implemented in the project.

## 1. Work Performance Index (WPI)
WPI is the primary KPI for evaluating employee efficiency. It is a normalized score from 0 to 100.

### The Formula
The WPI is a weighted combination of **productivity** and **speed**:
1. **Productive %**: (Engage Time / Total Shift Time) * 100.
2. **Normalized Speed**: A score based on `engage_per_ticket` relative to the team average.

### Category Assignment
Employees are categorized based on their WPI percentile:
*   **Top Performer**: Top 15% of the team.
*   **Core Performer**: Middle 50%.
*   **Needs Attention**: Bottom 35%.

## 2. Shift Classification (OT vs. REGULAR)
The system automatically classifies work into shifts based on the `action_time` timestamp:
*   **REGULAR**: `09:00:00 <= time < 18:30:00`
*   **OT (Overtime)**: Any time outside the Regular window.

## 3. 70% Threshold Intelligence
This rule identifies "Deep Work" capability.
*   **The Rule**: We measure what percentage of an employee's total tickets are resolved within a specific engagement threshold (usually 10 or 20 seconds depending on the team).
*   **Purpose**: Distinguishes between employees who handle many "quick" tickets versus those who handle complex "slow" tickets.

## 4. Engagement Buckets
All work is categorized into duration buckets to create the Engagement Heatmap.
*   **Step**: 10-second intervals.
*   **Buckets**: `0-10s`, `10-20s`, `20-30s`, `30-40s`, `40-50s`, `50-60s`, `60-70s`, `70-80s`, `80-90s`, `Over 90s`.
*   **Calculation**: Total Count per bucket / Total Ticket Count.

## 5. Tenure Banding
Tenure is calculated from the `Join Date` provided in the HR Employee Info file.
*   **New Employee**: `< 60 Days` of tenure.
*   **Tenured Employee**: `>= 60 Days` of tenure.
*   **Dashboard Impact**: Allows managers to compare new hires against experienced staff.

## 6. Data Validation Rules
The Engine and Dashboard enforce the following rules:
1. **Total Tickets > 0**: WPI is only calculated if an employee has at least 1 resolved ticket.
2. **Engagement Time > 0**: Productive % defaults to 0 if no engage time is recorded.
3. **Threshold Cleanup**: Employees with extremely low ticket volume (e.g., < 10 tickets per month) can be hidden from the dashboard view via a sidebar toggle to avoid skewing rankings.

## 7. "Total" Aggregation Logic
In the Dashboard, the "TOTAL" view sums the raw metrics of OT and REGULAR shifts before performing the final calculation. 
*   **Formula**: `Total_WPI = WPI_Calculation(Sum(OT_Metrics) + Sum(REGULAR_Metrics))`
*   **Warning**: You cannot simply average the OT WPI and REGULAR WPI scores; you must sum the raw units first to ensure a weighted accurate result.
