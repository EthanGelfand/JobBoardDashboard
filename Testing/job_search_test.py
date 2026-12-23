"""Search hospital job boards and save the results to a CSV for Excel."""
import csv
import sys
import time
from datetime import date

import requests

# Each search: "query" is sent to the job board. A result is kept only if its
# title contains every word in "title_must_have" (use [] to keep everything).
SEARCHES = [
    {"query": "Clinical Research Coordinator",
     "title_must_have": ["research", "coord"]},
]

# To add a Workday hospital, copy a line. From a URL like
# https://TENANT.wd1.myworkdayjobs.com/SITE
BOARDS = [
    {"hospital": "Mass General Brigham", "type": "workday",
     "host": "massgeneralbrigham.wd1.myworkdayjobs.com",
     "tenant": "massgeneralbrigham", "site": "MGBExternal"},
    {"hospital": "Tufts Medicine", "type": "workday",
     "host": "tuftsmedicine.wd1.myworkdayjobs.com",
     "tenant": "tuftsmedicine", "site": "Jobs"},
]

OUTPUT_FILE = "jobs.csv"
PAGE_SIZE = 20  # Workday's maximum per request
FIELDS = ["hospital", "title", "location", "posted", "job_id",
          "search", "url", "date_pulled"]


def search_workday(board, query, session):
    """Yield every posting a Workday board returns for one query."""
    base = f"https://{board['host']}"
    api = f"{base}/wday/cxs/{board['tenant']}/{board['site']}/jobs"
    offset, total = 0, None

    while True:
        response = session.post(api, timeout=30, json={
            "appliedFacets": {}, "limit": PAGE_SIZE,
            "offset": offset, "searchText": query,
        })
        response.raise_for_status()
        data = response.json()
        postings = data.get("jobPostings", [])
        if total is None:  # only trust the count from the first page
            total = data.get("total", 0)

        for job in postings:
            path = job.get("externalPath")
            if not path:
                continue
            yield {
                "title": job.get("title", ""),
                "location": job.get("locationsText", ""),
                "posted": job.get("postedOn", ""),
                "job_id": (job.get("bulletFields") or [""])[0],
                "url": f"{base}/{board['site']}{path}",
            }

        offset += PAGE_SIZE
        if not postings or offset >= total:
            break
        time.sleep(0.5)  # be polite to the server


# Non-Workday sites get their own function, registered here.
SCRAPERS = {"workday": search_workday}


def main():
    session = requests.Session()
    session.headers.update({"Accept": "application/json",
                            "User-Agent": "Mozilla/5.0 (personal job search)"})
    jobs, failures = {}, []

    for board in BOARDS:
        for search in SEARCHES:
            query = search["query"]
            print(f"{board['hospital']}: searching '{query}'...")
            kept = 0
            try:
                for job in SCRAPERS[board["type"]](board, query, session):
                    title = job["title"].lower()
                    if not all(w.lower() in title for w in search["title_must_have"]):
                        continue
                    # Keyed by URL so a job matching two searches appears once
                    jobs.setdefault(job["url"], {
                        **job, "hospital": board["hospital"],
                        "search": query, "date_pulled": date.today().isoformat(),
                    })
                    kept += 1
                print(f"  {kept} matching jobs")
            except (requests.RequestException, ValueError) as error:
                print(f"  FAILED: {error}")
                failures.append(board["hospital"])

    rows = sorted(jobs.values(), key=lambda j: (j["hospital"], j["title"]))
    # utf-8-sig makes Excel read special characters correctly
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved {len(rows)} jobs to {OUTPUT_FILE}")
    if failures:
        sys.exit(f"Some searches failed: {', '.join(failures)}")


if __name__ == "__main__":
    main()