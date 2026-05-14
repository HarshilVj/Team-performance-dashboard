"""
File Utility Functions
======================
Dynamic CSV file detection and parsing utilities
"""

from pathlib import Path
import re
from typing import List, Dict, Optional


from team_performance.dashboard.config.settings import settings

def _dashboard_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _project_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").exists():
            return parent
    return Path.cwd()


def _resolve_configured_path(configured: Optional[str]) -> Optional[Path]:
    if not configured:
        return None

    path = Path(configured)
    if path.is_absolute():
        return path

    project_relative = (_project_root() / path).resolve()
    cwd_relative = (Path.cwd() / path).resolve()

    if project_relative.exists():
        return project_relative
    if cwd_relative.exists():
        return cwd_relative

    return project_relative


def get_available_data_files(team: str = "Team (VSC, Stamping)") -> List[Dict[str, str]]:
    """
    Scan data directory and return all available CSV files
    
    Returns:
        List of dicts with 'path', 'filename', 'display_name', and 'sort_key'
    """
    # Resolve config paths from the dashboard app root so Streamlit can be
    # launched from either the dashboard folder or the project root.
    engine_path = _resolve_configured_path(settings.get("data_sources.preferred_engine_path", ""))
    fallback_path = _resolve_configured_path(settings.get("data_sources.fallback_local_path", "data"))
    
    data_dir = engine_path if engine_path and engine_path.exists() else fallback_path
    
    if not data_dir or not data_dir.exists():
        data_dir = _project_root() / "var" / "output"
        if not data_dir.exists():
            return []
    
    data_files = list(data_dir.glob("*.parquet"))
    
    # Filter by team prefix from settings
    vsc_prefix = settings.get("teams.vsc_stamping.prefix", "final(")
    sites_prefix = settings.get("teams.sites.prefix", "final_sites")
    
    if team == "Team (Sites)":
        data_files = [f for f in data_files if f.name.startswith(sites_prefix)]
    else:  # Team (VSC, Stamping)
        data_files = [f for f in data_files if f.name.startswith(vsc_prefix)]

    files = []
    for data_file in data_files:
        filename = data_file.name
        
        # Extract month-year pattern from filename
        # Example: final(Jan-2026).csv -> Jan-2026
        match = re.search(r'\(([A-Za-z]{3}-\d{4})\)', filename)
        
        if not match:
            continue

        month_year = match.group(1)
        display_name = format_month_display(month_year)
        sort_key = parse_month_for_sorting(month_year)
        
        files.append({
            'path': str(data_file.resolve()),
            'filename': filename,
            'month_key': month_year,
            'display_name': display_name,
            'sort_key': sort_key
        })
    
    # Sort by date (newest first)
    files.sort(key=lambda x: x['sort_key'], reverse=True)
    
    return files


def format_month_display(month_year: str) -> str:
    """
    Format month-year string for display
    
    Args:
        month_year: String like "Jan-2026"
    
    Returns:
        Formatted string like "January 2026"
    """
    month_map = {
        'Jan': 'January', 'Feb': 'February', 'Mar': 'March',
        'Apr': 'April', 'May': 'May', 'Jun': 'June',
        'Jul': 'July', 'Aug': 'August', 'Sep': 'September',
        'Oct': 'October', 'Nov': 'November', 'Dec': 'December'
    }
    
    try:
        parts = month_year.split('-')
        if len(parts) == 2:
            month_abbr, year = parts
            month_full = month_map.get(month_abbr, month_abbr)
            return f"{month_full} {year}"
    except:
        pass
    
    return month_year


def parse_month_for_sorting(month_year: str) -> str:
    """
    Convert month-year to sortable format
    
    Args:
        month_year: String like "Jan-2026"
    
    Returns:
        Sortable string like "2026-01"
    """
    month_to_num = {
        'Jan': '01', 'Feb': '02', 'Mar': '03', 'Apr': '04',
        'May': '05', 'Jun': '06', 'Jul': '07', 'Aug': '08',
        'Sep': '09', 'Oct': '10', 'Nov': '11', 'Dec': '12'
    }
    
    try:
        parts = month_year.split('-')
        if len(parts) == 2:
            month_abbr, year = parts
            month_num = month_to_num.get(month_abbr, '00')
            return f"{year}-{month_num}"
    except:
        pass
    
    return month_year


def get_latest_file(team: str = "Team (VSC, Stamping)") -> Optional[str]:
    """
    Get the most recent data file
    
    Returns:
        Path to the latest file, or None if no files found
    """
    files = get_available_data_files(team)
    
    if files:
        return files[0]['path']
    
    return None


def get_file_by_month(month_key: str, team: str = "Team (VSC, Stamping)") -> Optional[str]:
    """
    Get file path for a specific month
    
    Args:
        month_key: Month identifier like "Jan-2026"
    
    Returns:
        Path to the file, or None if not found
    """
    files = get_available_data_files(team)
    
    for file_info in files:
        if file_info['month_key'] == month_key:
            return file_info['path']
    
    return None

