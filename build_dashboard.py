"""Build the static GitHub Pages data file from the Days worksheet only."""

import json
import os
import tempfile
from pathlib import Path

from analysis.calculations import dashboard_data
from analysis.data_loader import DEFAULT_WORKBOOK, PROJECT_ROOT, load_days


OUTPUT = PROJECT_ROOT / "docs" / "data" / "dashboard.json"


def write_dashboard_json(data: dict, output: Path | str = OUTPUT) -> None:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(prefix="dashboard-", suffix=".json", dir=output.parent)
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, separators=(",", ":"))
            stream.write("\n")
        os.replace(temp_name, output)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def build_static_data(workbook: Path | str = DEFAULT_WORKBOOK, output: Path | str = OUTPUT) -> dict:
    days, warnings = load_days(workbook)
    data = dashboard_data(days, warnings, source_name=Path(workbook).name)
    write_dashboard_json(data, output)
    return data


if __name__ == "__main__":
    dashboard = build_static_data()
    print(
        f"Built {OUTPUT.relative_to(PROJECT_ROOT)} from Days: "
        f"{dashboard['summary']['days']} days, {dashboard['summary']['players']} players, "
        f"{len(dashboard['warnings'])} row(s) needing review."
    )
