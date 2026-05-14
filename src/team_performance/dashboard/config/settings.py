import yaml
from pathlib import Path


class DashboardSettings:
    """
    Manager for dashboard configuration loaded from the unified project config.
    """
    _instance = None
    _config = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(DashboardSettings, cls).__new__(cls)
            cls._instance._load_config()
        return cls._instance

    def _load_config(self):
        config_path = self._project_root() / "config" / "config.yaml"
        if not config_path.exists():
            config_path = Path(__file__).parent / "config.yaml"

        try:
            with open(config_path, "r", encoding="utf-8") as f:
                self._config = yaml.safe_load(f)
        except Exception as e:
            print(f"Error loading config.yaml: {e}")
            self._config = {}

    def _project_root(self) -> Path:
        for parent in Path(__file__).resolve().parents:
            if (parent / "pyproject.toml").exists():
                return parent
        return Path.cwd()

    def get(self, key_path, default=None):
        """
        Get value using dot notation, for example data_sources.preferred_engine_path.
        """
        parts = key_path.split(".")
        current = self._config

        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return default
        return current


settings = DashboardSettings()
