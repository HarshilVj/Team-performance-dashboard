from pathlib import Path

import pandas as pd

from team_performance.dashboard.views import comparison as comparison_view


def test_comparison_view_does_not_use_plotly():
    source = Path(comparison_view.__file__).read_text(encoding="utf-8")

    assert "plotly" not in source.lower()
    assert "st.plotly_chart" not in source


def test_dashboard_package_does_not_depend_on_plotly():
    dashboard_root = Path(comparison_view.__file__).parents[1]
    offenders = []
    for path in dashboard_root.rglob("*.py"):
        source = path.read_text(encoding="utf-8").lower()
        if "plotly" in source or "st.plotly_chart" in source:
            offenders.append(str(path.relative_to(dashboard_root)))

    assert offenders == []


def test_numeric_table_keeps_numeric_nulls():
    raw = pd.DataFrame(
        {
            "Employee": ["A", None],
            "January 2026": [91.123, None],
            "February 2026": [87.987, 65.555],
        }
    )

    formatted = comparison_view._format_numeric_table(raw)

    assert formatted["Employee"].tolist() == ["A", ""]
    assert pd.api.types.is_numeric_dtype(formatted["January 2026"])
    assert pd.isna(formatted.loc[1, "January 2026"])
    assert formatted.loc[0, "January 2026"] == 91.12
