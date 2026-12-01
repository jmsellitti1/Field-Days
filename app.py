from datetime import datetime, timezone

from flask import Flask, jsonify, send_from_directory

from analysis.calculations import dashboard_data
from analysis.data_loader import DEFAULT_WORKBOOK, PROJECT_ROOT, load_days
from build_dashboard import write_dashboard_json


app = Flask(__name__, static_folder=str(PROJECT_ROOT / "docs"), static_url_path="")
DASHBOARD_OUTPUT = PROJECT_ROOT / "docs" / "data" / "dashboard.json"
_snapshot_signature = None
_snapshot_data = None


@app.get("/")
def index():
    return send_from_directory(PROJECT_ROOT / "docs", "index.html")


@app.get("/data/dashboard.json")
def dashboard():
    global _snapshot_signature, _snapshot_data
    try:
        stat = DEFAULT_WORKBOOK.stat()
        signature = (stat.st_mtime_ns, stat.st_size)
        if signature != _snapshot_signature or _snapshot_data is None:
            days, warnings = load_days(DEFAULT_WORKBOOK)
            refreshed = dashboard_data(days, warnings, source_name=DEFAULT_WORKBOOK.name)
            refreshed["metadata"]["generated_at"] = datetime.now(timezone.utc).isoformat()
            write_dashboard_json(refreshed, DASHBOARD_OUTPUT)
            _snapshot_data = refreshed
            _snapshot_signature = signature
        return jsonify(_snapshot_data)
    except Exception as exc:
        return jsonify({"error": str(exc)}), 503


@app.get("/health")
def health_check():
    return jsonify({"status": "healthy", "message": "Field Days dashboard is running"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=True)
