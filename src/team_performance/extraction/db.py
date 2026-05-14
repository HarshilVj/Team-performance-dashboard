from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable

import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from team_performance.settings import Settings

logger = logging.getLogger(__name__)


RAW_QUERY_FILES = {
    "state_operations_audits": "state_operations_audits_raw.sql",
    "multi_reject": "multi_reject_raw.sql",
    "status_logs": "status_logs_raw.sql",
    "vt_states": "vt_states_raw.sql",
    "lorry_receipts": "lorry_receipts_raw.sql",
    "vehicle_trips": "vehicle_trips_raw.sql",
    "admin": "admin_raw.sql",
    "wrong_merge_flags": "wrong_merge_flags_raw.sql",
}


@dataclass
class DatabaseClient:
    settings: Settings

    def __post_init__(self) -> None:
        db_uri_template = self.settings.get("database.db_uri")
        if not db_uri_template:
            raise ValueError("database.db_uri is missing from config.")
        self.db_uri = self.settings.interpolate_env(db_uri_template)
        self.max_retries = int(self.settings.get("database.max_retries", 3))
        self.retry_sleep_seconds = int(self.settings.get("database.retry_sleep_seconds", 30))
        self.engine = self._create_engine()

    def _create_engine(self) -> Engine:
        statement_timeout = int(self.settings.get("database.statement_timeout_ms", 300000))
        connect_args = {}
        if self.db_uri.startswith("postgresql"):
            connect_args["options"] = f"-c statement_timeout={statement_timeout}"
        return create_engine(self.db_uri, pool_pre_ping=True, connect_args=connect_args)

    def read_sql_file(self, path: Path, params: dict) -> pd.DataFrame:
        query = path.read_text(encoding="utf-8", errors="ignore")
        for attempt in range(1, self.max_retries + 1):
            try:
                started = time.perf_counter()
                with self.engine.connect() as connection:
                    frame = pd.read_sql(text(query), connection, params=params)
                logger.info(
                    "Query %s returned %s rows in %.2fs",
                    path.name,
                    len(frame),
                    time.perf_counter() - started,
                )
                return frame
            except Exception:
                logger.exception("Query attempt %s/%s failed: %s", attempt, self.max_retries, path)
                if attempt == self.max_retries:
                    raise
                time.sleep(self.retry_sleep_seconds)
        raise RuntimeError(f"Unable to execute query: {path}")


def write_frame(frame: pd.DataFrame, output_path: Path, output_format: str = "csv") -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = ".parquet" if output_format == "parquet" else ".csv"
    if output_path.suffix.lower() != suffix:
        output_path = output_path.with_suffix(suffix)

    temp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    if output_format == "parquet":
        frame.to_parquet(temp_path, index=False)
    else:
        frame.to_csv(temp_path, index=False)

    try:
        if output_path.exists():
            try:
                output_path.unlink()
            except OSError:
                pass
        import shutil
        shutil.move(str(temp_path), str(output_path))
    except Exception:
        # Fallback if hard file lock exists
        try:
            if temp_path.exists():
                temp_path.replace(output_path)
        except Exception as e:
            logger.warning("File atomic move fallback warning for %s: %s", output_path.name, e)
            
    logger.info("Wrote %s rows to %s", len(frame), output_path)
    return output_path


def read_frame(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    return pd.read_csv(path)


class RawExtractor:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client = DatabaseClient(settings)
        self.query_dir = Path(__file__).resolve().parent / "queries"
        self.output_format = str(settings.get("database.output_format", "csv")).lower()
        self.last_run_metrics: list[dict] = []

    def extract_range(
        self,
        start_time: datetime,
        end_time: datetime,
        output_dir: Path,
        query_names: Iterable[str] | None = None,
    ) -> dict[str, Path]:
        params = {"start_time": start_time, "end_time": end_time}
        selected = list(query_names or RAW_QUERY_FILES.keys())
        outputs: dict[str, Path] = {}
        self.last_run_metrics = []

        for name in selected:
            filename = RAW_QUERY_FILES[name]
            query_path = self.query_dir / filename
            query_started = time.perf_counter()
            frame = self.client.read_sql_file(query_path, params)
            query_seconds = round(time.perf_counter() - query_started, 3)
            write_started = time.perf_counter()
            outputs[name] = write_frame(frame, output_dir / name, self.output_format)
            write_seconds = round(time.perf_counter() - write_started, 3)
            self.last_run_metrics.append(
                {
                    "name": name,
                    "query_file": filename,
                    "rows": len(frame),
                    "query_seconds": query_seconds,
                    "write_seconds": write_seconds,
                    "output_path": str(outputs[name]),
                }
            )

        return outputs
