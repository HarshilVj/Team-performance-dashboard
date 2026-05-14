# 08. Deployment Documentation

This section provides instructions for deploying the project to a production server.

## 1. Environment Setup

### Prerequisites
*   Python 3.11 or higher.
*   PostgreSQL 14+ (Source Database).
*   Docker & Docker Compose (Recommended for Production).
*   Jenkins (For Daily Automation).

### Initial Installation
```bash
# Clone the repository
git clone <repo_url>
cd Team_Performance_Dashboard(Official)

# Create Virtual Environment
python -m venv .venv
source .venv/bin/activate  # or .venv\Scripts\activate on Windows

# Install Dependencies
python -m pip install --upgrade pip
python -m pip install -e .
```

## 2. Configuration & Secrets
Create a `.env` file in the project root with the following variables:
```env
DB_HOST=your_db_host
DB_PORT=5432
DB_NAME=your_db_name
DB_USER=your_user
DB_PASS=your_pass

GEMINI_API_KEY=your_key  # Optional for AI Insights
```

## 3. Automation with Jenkins
The included `Jenkinsfile` is configured to handle daily database extractions.
1.  **Create a New Jenkins Pipeline**: Point it to the `Jenkinsfile` in this repo.
2.  **Cron Schedule**: The pipeline has a built-in trigger (`H 2 * * *`) that runs every day at 2:00 AM.
3.  **Command**: It executes `python -m team_performance.cli extract-yesterday`.

## 4. Production Deployment (Docker)
Use the included `Dockerfile` for a stable, containerized deployment.
```bash
# Build the Image
docker build -t performance-dashboard .

# Run the Container
# IMPORTANT: Mount a persistent volume for the 'var' folder
docker run -d \
  -p 8501:8501 \
  -v $(pwd)/var:/app/var \
  --env-file .env \
  --name dashboard \
  performance-dashboard
```

## 5. Running Commands Manually

### Launching the Dashboard
```bash
python -m streamlit run app.py
```

### Manually Running the Engine for a specific Month
```bash
python -m team_performance.cli run-month --year 2026 --month 03
```

### Inspecting Config
```bash
python -m team_performance.cli inspect
```

## 6. Troubleshooting
*   **Module Not Found**: Ensure you installed the package in editable mode (`pip install -e .`).
*   **Database Connection Failed**: Verify your `.env` file and firewall access to the PostgreSQL server.
*   **Empty Dashboard**: Ensure `.parquet` files exist in `var/output/`. If not, run the Engine manually or upload the monthly CSVs via the UI.
