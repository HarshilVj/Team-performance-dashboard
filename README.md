# Team Performance

Unified Streamlit dashboard and monthly performance engine.

## Runtime Layout

- `src/team_performance/dashboard`: Streamlit UI
- `src/team_performance/engine`: monthly merge/export processors
- `src/team_performance/extraction`: optimized DB extraction queries
- `src/team_performance/orchestration`: production month runner
- `var`: runtime data, uploads, outputs, locks, and logs

## Local Commands

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m team_performance.cli inspect
.\.venv\Scripts\python.exe -m team_performance.cli extract-yesterday
.\.venv\Scripts\python.exe -m team_performance.cli extract-day --date 2026-04-01
.\.venv\Scripts\python.exe -m team_performance.cli run-month --year 2026 --month 03
.\.venv\Scripts\python.exe -m team_performance.cli dashboard
```

The dashboard can also be launched with:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Jenkins And Server Notes

Jenkins should install the package from the repository root, run tests, then deploy the same source tree or Docker image. Runtime folders under `var` should be persisted on the server and not treated as source code.

For Docker deployments, mount a persistent volume at `/app/var` so uploaded monthly files, generated reports, extraction cache, run locks, and logs survive container replacement.

The included `Jenkinsfile` has a daily timer. Timer builds, or manual builds with `RUN_DAILY_EXTRACT=true`, run yesterday's DB extraction after validation.

## Daily Incremental Extraction

Run this command from a scheduler every day after DB data for yesterday is complete:

```powershell
py -m team_performance.cli extract-yesterday
```

The daily command only extracts DB data and prepares one cached performance batch. It does not need Attendance, Employee Info, or PSA files, and it does not create the monthly final report. At month end, upload the three monthly source files and run `run-month`; the monthly run will reuse the daily batches that already exist.

Use `--force-extract` only when yesterday's DB source data changed and the cached batch must be rebuilt.
