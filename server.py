"""Local server: serves the job board and runs searches from the web page.

Start it from the project root:
    python server.py
"""
import json
import threading
import webbrowser
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, request, send_from_directory

from job_search import HOSPITALS, DEFAULT_ROLES, search_jobs

EASTERN = ZoneInfo("America/New_York")
PAGE_DIR = Path("docs").resolve()
CSV_DIR = Path("output")
MAX_ROLES = 15
MAX_KEYWORDS = 15
# Needed for filtering, but not by the page
INTERNAL_KEYS = {"description", "detail_url"}

app = Flask(__name__)
search_lock = threading.Lock()  # only one search at a time


@app.get("/")
def index():
    return send_from_directory(PAGE_DIR, "index.html")


@app.get("/jobs_latest.json")
def latest():
    return send_from_directory(PAGE_DIR, "jobs_latest.json", max_age=0)


@app.get("/options")
def options():
    """Lets the page build its hospital checkboxes from job_search.py."""
    return jsonify(
        hospitals={key: board["name"] for key, board in HOSPITALS.items()},
        default_roles=DEFAULT_ROLES,
    )


def clean_list(value):
    """Accepts a list or a comma-separated string and returns a clean list."""
    if isinstance(value, str):
        value = value.split(",")
    return [str(item).strip() for item in value or [] if str(item).strip()]


@app.post("/run-search")
def run_search():
    body = request.get_json(silent=True) or {}

    hospitals = clean_list(body.get("hospitals"))
    roles = clean_list(body.get("roles"))
    keywords = clean_list(body.get("keywords"))
    strict = bool(body.get("strict_titles", True))

    if not hospitals:
        return jsonify(error="Choose at least one hospital."), 400
    unknown = [key for key in hospitals if key != "all" and key not in HOSPITALS]
    if unknown:
        return jsonify(error=f"Unknown hospitals: {', '.join(unknown)}"), 400
    if "all" in hospitals:
        hospitals = ["all"]
    if not roles and not keywords:
        return jsonify(error="Enter at least one job title or keyword."), 400
    if len(roles) > MAX_ROLES:
        return jsonify(error=f"Use at most {MAX_ROLES} job titles per search."), 400
    if len(keywords) > MAX_KEYWORDS:
        return jsonify(error=f"Use at most {MAX_KEYWORDS} keywords per search."), 400

    if not search_lock.acquire(blocking=False):
        return jsonify(error="A search is already running. Wait for it to finish."), 409
    try:
        CSV_DIR.mkdir(exist_ok=True)
        PAGE_DIR.mkdir(exist_ok=True)
        now = datetime.now(EASTERN)
        csv_path = CSV_DIR / f"jobs_{now:%Y%m%d_%H%M}.csv"

        # With no titles, search_jobs searches by the keywords instead
        jobs, failures = search_jobs(hospitals, roles or None, strict,
                                     str(csv_path), keywords=keywords or None)

        # Keep the last good results if every search was blocked
        if jobs or not failures:
            page_jobs = [{k: v for k, v in job.items() if k not in INTERNAL_KEYS}
                         for job in jobs]
            payload = {"generated_at": now.strftime("%Y-%m-%d %H:%M %Z"),
                       "generated_at_iso": now.isoformat(timespec="seconds"),
                       "count": len(page_jobs), "failures": failures,
                       "jobs": page_jobs}
            (PAGE_DIR / "jobs_latest.json").write_text(
                json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        return jsonify(count=len(jobs), failures=failures)
    finally:
        search_lock.release()


if __name__ == "__main__":
    threading.Timer(1.5, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(host="127.0.0.1", port=5000)