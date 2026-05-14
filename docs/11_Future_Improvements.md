# 11. Future Improvements & Scalability

This document outlines potential enhancements to the **Team Performance Dashboard** for future development phases.

## 1. Automation & Pipeline
*   **Real-time Processing**: Currently, the dashboard is updated monthly. Future versions could implement a "Rolling 7-Day" view that processes daily batches every night so managers can see performance trends without waiting for month-end.
*   **Airflow Integration**: If the number of teams grows significantly, migrating from Jenkins to **Apache Airflow** would provide better task dependency management and retry logic.
*   **Auto-Upload**: Work with the HR/Ops teams to automate the delivery of Attendance and PSA files to a secure S3 bucket or SFTP server, eliminating the manual upload step.

## 2. Technical Debt & Refactoring
*   **Type Hinting**: Expand the use of Python type hints across all modules to improve code reliability and IDE support.
*   **Unit Test Coverage**: Increase the coverage of the `engine/processors` via Pytest to catch edge cases in WPI calculations early.
*   **SQL Optimization**: Periodically review the `extraction/queries/*.sql` files to ensure they are using the best indexes as the production database grows.

## 3. UI/UX Enhancements
*   **Custom Theme Toggle**: Allow users to switch between Light and Dark modes dynamically (currently locked to Dark in `config.toml`).
*   **PDF Export**: Implement a feature to export the "Executive Overview" or "Leaderboard" as a professional PDF report for executive meetings.
*   **Advanced AI Insights**: Enhance the Gemini integration to allow "Chat with your Data," where users can ask questions like *"Why did Team A's productivity drop in the second week of March?"*

## 4. Security & Compliance
*   **User Authentication**: Currently, the dashboard assumes it is running in a secure internal network. Adding **OAuth2** or **LDAP** integration would allow for individual user permissions and audit logs.
*   **Data Masking**: Implement logic to mask or anonymize employee names for external audits or training purposes.

## 5. Cloud Migration
*   **Serverless Execution**: Move the Engine logic to **AWS Lambda** or **Google Cloud Functions** to reduce infrastructure costs.
*   **Managed Database**: Migrate the local `var/` warehouse to a managed cloud storage like **AWS S3** or **Azure Blob Storage** for 99.9% durability and multi-region availability.
