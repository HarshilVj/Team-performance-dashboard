from __future__ import annotations

import calendar
import json
import logging
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import yaml

from team_performance.extraction.db import RAW_QUERY_FILES, RawExtractor, write_frame
from team_performance.processing.sql_equivalent import build_sql_equivalent_output, load_raw_directory
from team_performance.settings import Settings

logger = logging.getLogger(__name__)


@dataclass
class ProductionMonthRunner:
    settings: Settings
    job_id: str | None = None

    def extract_day(self, target_date: date | datetime, force_extract: bool = False) -> dict:
        """Extract and process one DB day into the reusable performance batch cache."""
        day = self._as_day_start(target_date)
        self._progress(1, f"Preparing daily DB extraction for {day:%Y-%m-%d}")
        config_path = self.settings.path("paths.engine_config")
        raw_root = self.settings.path("paths.raw")
        output_dir = self.settings.path("paths.output")
        batches_dir = self.settings.path("paths.batches")
        self._write_runtime_engine_config(
            base_config_path=config_path,
            runtime_config_path=self._runtime_engine_config_path(),
            project_root=self.settings.root,
            raw_dir=raw_root,
            output_dir=output_dir,
            batches_dir=batches_dir,
            year=day.year,
            month=day.month,
        )

        result, _ = self._prepare_performance_day(
            day=day,
            raw_root=raw_root,
            batches_dir=batches_dir,
            force_extract=force_extract,
            extractor=None,
            start_percent=10,
            done_percent=100,
            display_label=f"for {day:%Y-%m-%d}",
        )
        self._progress(100, "Daily DB extraction completed")
        return result

    def run_month(self, year: int, month: int, force_extract: bool = False) -> dict:
        self._progress(1, "Preparing monthly run")
        config_path = self.settings.path("paths.engine_config")
        raw_root = self.settings.path("paths.raw")
        output_dir = self.settings.path("paths.output")
        batches_dir = self.settings.path("paths.batches")
        runtime_config_path = self._write_runtime_engine_config(
            base_config_path=config_path,
            runtime_config_path=self._runtime_engine_config_path(),
            project_root=self.settings.root,
            raw_dir=raw_root,
            output_dir=output_dir,
            batches_dir=batches_dir,
            year=year,
            month=month,
        )

        start_date = datetime(year, month, 1)
        days_in_month = calendar.monthrange(year, month)[1]
        end_date = start_date + timedelta(days=days_in_month)

        if force_extract:
            self._clean_month_batches(batches_dir, year, month)

        extractor = None
        day = start_date
        day_index = 0
        batch_outputs = []
        timings = []

        while day < end_date:
            start_pct = 5 + int((day_index / days_in_month) * 70)
            done_pct = 5 + int(((day_index + 1) / days_in_month) * 70)
            result, extractor = self._prepare_performance_day(
                day=day,
                raw_root=raw_root,
                batches_dir=batches_dir,
                force_extract=force_extract,
                extractor=extractor,
                start_percent=start_pct,
                done_percent=done_pct,
                display_label=f"{day_index + 1}/{days_in_month} ({day:%Y-%m-%d})",
            )
            batch_outputs.append(result["batch_path"])
            timings.append(result)
            day = day + timedelta(days=1)
            day_index += 1

        self._progress(80, "Merging attendance, employee info, PSA, and sites data")
        final_df = self._run_engine_processors(runtime_config_path)
        self._progress(98, "Final reports exported")
        self._progress(100, "Completed")
        return {
            "year": year,
            "month": month,
            "days": days_in_month,
            "batch_outputs": batch_outputs,
            "timings": timings,
            "final_rows": 0 if final_df is None else len(final_df),
        }

    def _prepare_performance_day(
        self,
        day: datetime,
        raw_root: Path,
        batches_dir: Path,
        force_extract: bool,
        extractor: RawExtractor | None,
        start_percent: int,
        done_percent: int,
        display_label: str,
    ) -> tuple[dict, RawExtractor | None]:
        next_day = day + timedelta(days=1)
        month_raw_root = raw_root / "modern_extracts" / f"{day:%Y%m}"
        raw_day_dir = month_raw_root / day.strftime("%Y%m%d")
        batch_path = batches_dir / f"batch_{day:%Y%m%d}_0000_0000.csv"
        month_raw_root.mkdir(parents=True, exist_ok=True)
        batches_dir.mkdir(parents=True, exist_ok=True)

        if force_extract and batch_path.exists():
            batch_path.unlink()

        if not force_extract and self._valid_batch_file(batch_path):
            logger.info("Reusing existing modern batch %s", batch_path.name)
            self._progress(start_percent, f"Reusing cached DB performance batch {display_label}")
            self._progress(done_percent, f"Ready DB performance batch {display_label}")
            return (
                {
                    "date": day.date().isoformat(),
                    "batch_path": str(batch_path),
                    "rows": None,
                    "seconds": 0,
                    "raw_queries": [],
                    "reused": True,
                    "reused_raw": False,
                },
                extractor,
            )

        started = time.perf_counter()
        reused_raw = False
        if not force_extract and self._valid_raw_extract_dir(raw_day_dir):
            reused_raw = True
            self._progress(start_percent, f"Reusing local raw DB extract {display_label}")
        else:
            self._clean_directory(raw_day_dir)
            self._progress(start_percent, f"Extracting and processing DB data {display_label}")
            if extractor is None:
                extractor = RawExtractor(self.settings)
            extractor.extract_range(day, next_day, raw_day_dir)
            self._write_raw_success(raw_day_dir, day, next_day, extractor.last_run_metrics)

        frames = load_raw_directory(raw_day_dir)
        performance_df = build_sql_equivalent_output(frames)
        write_frame(performance_df, batch_path, "csv")
        elapsed = round(time.perf_counter() - started, 3)
        raw_queries = [] if reused_raw or extractor is None else extractor.last_run_metrics

        logger.info(
            "Prepared modern batch %s with %s rows in %.2fs%s",
            batch_path.name,
            len(performance_df),
            elapsed,
            " using cached raw data" if reused_raw else "",
        )
        self._progress(done_percent, f"Prepared DB performance batch {display_label}")
        return (
            {
                "date": day.date().isoformat(),
                "batch_path": str(batch_path),
                "rows": len(performance_df),
                "seconds": elapsed,
                "raw_queries": raw_queries,
                "reused": False,
                "reused_raw": reused_raw,
            },
            extractor,
        )

    @staticmethod
    def _as_day_start(value: date | datetime) -> datetime:
        return datetime(value.year, value.month, value.day)

    def _runtime_engine_config_path(self) -> Path:
        run_state_dir = self.settings.path("paths.run_state")
        run_state_dir.mkdir(parents=True, exist_ok=True)
        return run_state_dir / "engine_runtime.yaml"

    @staticmethod
    def _write_runtime_engine_config(
        base_config_path: Path,
        runtime_config_path: Path,
        project_root: Path,
        raw_dir: Path,
        output_dir: Path,
        batches_dir: Path,
        year: int,
        month: int,
    ) -> Path:
        with base_config_path.open("r", encoding="utf-8") as handle:
            config = yaml.safe_load(handle) or {}
        config["base_dir"] = str(project_root)
        config["month"] = f"{month:02d}"
        config["year"] = str(year)
        config.setdefault("paths", {})
        config["paths"]["raw"] = str(raw_dir)
        config["paths"]["output"] = str(output_dir)
        config["paths"]["batches"] = str(batches_dir)
        runtime_config_path.parent.mkdir(parents=True, exist_ok=True)
        with runtime_config_path.open("w", encoding="utf-8") as handle:
            yaml.safe_dump(config, handle, sort_keys=False)
        return runtime_config_path

    @staticmethod
    def _clean_month_batches(batches_dir: Path, year: int, month: int) -> None:
        batches_dir.mkdir(parents=True, exist_ok=True)
        pattern = f"batch_{year}{month:02d}*.csv"
        for path in batches_dir.glob(pattern):
            path.unlink()

    @staticmethod
    def _valid_batch_file(path: Path) -> bool:
        return path.exists() and path.is_file() and path.stat().st_size > 0

    @staticmethod
    def _valid_raw_extract_dir(path: Path) -> bool:
        success_path = path / "_SUCCESS.json"
        if not success_path.exists():
            return False
        try:
            metadata = json.loads(success_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return False
        expected = set(RAW_QUERY_FILES.keys())
        extracted = set(metadata.get("extracts", []))
        if not expected.issubset(extracted):
            return False
        for name in expected:
            if not (path / f"{name}.csv").exists() and not (path / f"{name}.parquet").exists():
                return False
        return True

    @staticmethod
    def _write_raw_success(raw_dir: Path, start_time: datetime, end_time: datetime, metrics: list[dict]) -> None:
        metadata = {
            "start_time": start_time.isoformat(sep=" "),
            "end_time": end_time.isoformat(sep=" "),
            "extracts": list(RAW_QUERY_FILES.keys()),
            "metrics": metrics,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        (raw_dir / "_SUCCESS.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    @staticmethod
    def _clean_directory(path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        for child in path.iterdir():
            if child.is_dir():
                ProductionMonthRunner._clean_directory(child)
                child.rmdir()
            else:
                child.unlink()

    @staticmethod
    def _run_engine_processors(config_path: Path):
        from team_performance.engine.orchestrator import PipelineOrchestrator

        orchestrator = PipelineOrchestrator(str(config_path))
        return orchestrator.run_all()

    def _progress(self, percent: int, message: str) -> None:
        percent = max(0, min(100, int(percent)))
        print(f"PROGRESS|{percent}|{message}", flush=True)
        if self.job_id:
            try:
                from team_performance.auth.models import update_job_progress
                update_job_progress(self.job_id, "RUNNING", percent, message)
            except Exception as e:
                logger.warning("Failed to commit progress directly to auth tracking registry: %s", e)
