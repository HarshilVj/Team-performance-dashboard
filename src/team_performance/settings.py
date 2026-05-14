from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    root: Path
    config: dict[str, Any]

    def get(self, key_path: str, default: Any = None) -> Any:
        current: Any = self.config
        for part in key_path.split("."):
            if not isinstance(current, dict) or part not in current:
                return default
            current = current[part]
        return current

    def path(self, key_path: str, default: str | None = None) -> Path:
        value = self.get(key_path, default)
        if value is None:
            raise KeyError(f"Missing path setting: {key_path}")
        path = Path(str(value))
        return path if path.is_absolute() else self.root / path

    def interpolate_env(self, value: str) -> str:
        import re

        def replace_match(match):
            var_name = match.group(1)
            env_val = os.getenv(var_name)
            if env_val is None:
                raise KeyError(
                    f"Environment variable '{var_name}' is required by the configuration but was not found in .env or system environment."
                )
            return env_val

        # Regex for ${VAR_NAME}
        pattern = re.compile(r"\$\{([^}]+)\}")
        return pattern.sub(replace_match, value)


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_settings(config_path: str | Path | None = None) -> Settings:
    root = project_root()
    load_dotenv(root / ".env")

    selected = Path(
        config_path
        or os.getenv("TEAM_PERFORMANCE_CONFIG", "")
        or root / "config" / "config.yaml"
    )
    if not selected.is_absolute():
        selected = root / selected

    with selected.open("r", encoding="utf-8") as handle:
        config = yaml.safe_load(handle) or {}

    return Settings(root=root, config=config)
