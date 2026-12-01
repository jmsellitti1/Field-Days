"""Compatibility entry point for the GitHub Pages data build.

The historical script also edited summary worksheets inside the workbook. That
workflow is retired: only the Days worksheet is read, and the workbook is never
written. Use ``python build_dashboard.py`` to refresh the static site data.
"""

from build_dashboard import build_static_data


def main() -> int:
    dashboard = build_static_data()
    print(
        f"Built dashboard data from Days: {dashboard['summary']['days']} field days, "
        f"{dashboard['summary']['players']} players."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
