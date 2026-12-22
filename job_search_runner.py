"""Wrapper around job_search.search_jobs for automated runs.

Settings come from environment variables so the same script works
locally, in GitHub Actions, and from a future web app:
    HOSPITALS      comma-separated keys or "all"       (default: all)
    ROLES          comma-separated job titles           (default: built-in)
    STRICT_TITLES  "false" to keep every result         (default: true)
    CSV_DIR        where timestamped CSVs are written   (default: output)
    PAGE_DIR       where jobs_latest.json is written    (default: docs)
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from job_search import search_jobs

EASTERN = ZoneInfo("America/New_York")


def split_env(name, default=None):
    """Turn "a, b ,c" into ["a", "b", "c"]. Empty or unset gives default."""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    return [item.strip() for item in raw.split(",") if item.strip()]


def main():
    hospitals = split_env("HOSPITALS", ["all"])
    roles = split_env("ROLES")  # None lets search_jobs use its defaults
    strict = os.getenv("STRICT_TITLES", "true").lower() != "false"
    csv_dir = Path(os.getenv("CSV_DIR", "output"))
    page_dir = Path(os.getenv("PAGE_DIR", "docs"))
    csv_dir.mkdir(parents=True, exist_ok=True)
    page_dir.mkdir(parents=True, exist_ok=True)

    now = datetime.now(EASTERN)
    csv_path = csv_dir / f"jobs_{now:%Y%m%d_%H%M}.csv"

    jobs, failures = search_jobs(hospitals, roles, strict, str(csv_path))

    # Overwrite the page data only if this run found jobs, or if every
    # search finished without errors. A run where everything was blocked
    # keeps the last good results on the page.
    if jobs or not failures:
        payload = {"generated_at": now.strftime("%Y-%m-%d %H:%M %Z"),
               "generated_at_iso": now.isoformat(timespec="seconds"),
               "count": len(jobs), "failures": failures, "jobs": jobs}
        (page_dir / "jobs_latest.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        print("No results this run, so the last saved jobs_latest.json was kept.")

    if failures:
        print(f"Some searches failed: {', '.join(failures)}")
        sys.exit(1)  # non-zero exit makes GitHub Actions mark the run as failed


if __name__ == "__main__":
    main()