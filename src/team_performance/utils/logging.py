from __future__ import annotations

import logging
import logging.config
from pathlib import Path

import yaml


def configure_logging(root: Path) -> None:
    logs_dir = root / "var" / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    config_path = root / "config" / "logging.yaml"

    if not config_path.exists():
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        )
        return

    with config_path.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}

    logging.config.dictConfig(config)
