"""Search hospital job boards and save the results to a CSV for Excel.

From other Python code:
    from job_search import search_jobs
    jobs, failures = search_jobs(["mgb"], ["Clinical Research Coordinator"])

From the command line:
    python job_search.py --hospitals mgb tufts --roles "Research Assistant"
"""
import argparse
import csv
import html
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import requests
import json
import re

# To add a Workday hospital, copy an entry. From a URL like
# https://TENANT.wd1.myworkdayjobs.com/SITE
HOSPITALS = {
    "mgb": {"name": "Mass General Brigham", "type": "workday",
            "host": "massgeneralbrigham.wd1.myworkdayjobs.com",
            "tenant": "massgeneralbrigham", "site": "MGBExternal"},
    "tufts": {"name": "Tufts Medicine", "type": "workday",
              "host": "tuftsmedicine.wd1.myworkdayjobs.com",
              "tenant": "tuftsmedicine", "site": "Jobs"},
    "bmc": {"name": "Boston Medical Center", "type": "workday",
            "host": "bmc.wd1.myworkdayjobs.com",
            "tenant": "bmc", "site": "BMC"},
    "bilh": {"name": "Beth Israel Lahey Health", "type": "workday",
             "host": "bilh.wd1.myworkdayjobs.com",
             "tenant": "bilh", "site": "External"},
    "danafarber": {"name": "Dana-Farber", "type": "workday",
                   "host": "danafarber.wd5.myworkdayjobs.com",
                   "tenant": "danafarber", "site": "dana-farber"},
    "bch": {"name": "Boston Children's Hospital", "type": "jsonp",
            "api": "https://jobsapi-google.m-cloud.io/api/job/search",
            "company": "companies/8fb8d45a-cbb2-48b9-b438-d16a91fb3bef",
            "filter": 'ats_portalid="Kenexa"',
            "callback": "CWS.jobs.jobCallback", "page_size": 12},
}

DEFAULT_ROLES = ["Clinical Research Coordinator"]
PAGE_SIZE = 20       # Workday's maximum per request
MAX_ATTEMPTS = 4     # tries per page when the site returns 429
PAGE_DELAY = 1       # seconds between pages of results
SEARCH_DELAY = 0.5     # seconds between separate searches
FIELDS = ["hospital", "title", "location", "posted", "job_id",
          "role_searched", "matched_keywords", "url", "date_pulled"]


def post_with_retry(session, url, payload):
    """POST once, retrying with a growing wait if the site says 429 Too Many Requests."""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = session.post(url, timeout=30, json=payload)
        if response.status_code != 429 or attempt == MAX_ATTEMPTS:
            return response
        time.sleep(10 * attempt)  # wait 10, 20, then 30 seconds
    return response


def search_workday(board, query, session):
    """Yield every posting a Workday board returns for one query."""
    base = f"https://{board['host']}"
    api = f"{base}/wday/cxs/{board['tenant']}/{board['site']}/jobs"
    offset, total = 0, None

    while True:
        response = post_with_retry(session, api, {
            "appliedFacets": {}, "limit": PAGE_SIZE,
            "offset": offset, "searchText": query,
        })
        response.raise_for_status()  # a 429 that persists raises here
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
                "detail_url": f"{base}/wday/cxs/{board['tenant']}/{board['site']}{path}",
            }

        offset += PAGE_SIZE
        if not postings or offset >= total:
            break
        time.sleep(PAGE_DELAY)  # be polite to the server


# Matches JSONP like CWS.jobs.jobCallback({...}), whatever the callback name is
JSONP_RE = re.compile(r"^\s*[\w.]+\((.*)\)\s*;?\s*$", re.S)


def search_jsonp(board, query, session):
    """Yield every posting a JSONP job API returns for one query."""
    offset, total = 0, None

    while True:
        response = session.get(board["api"], timeout=30, params={
            "callback": board["callback"],
            "pageSize": board["page_size"],
            "offset": offset,
            "companyName": board["company"],
            "query": query,
            "customAttributeFilter": board["filter"],
            "orderBy": "relevance desc",
        })
        response.raise_for_status()

        match = JSONP_RE.match(response.text)
        if not match:
            raise ValueError("response was not in the expected JSONP format")
        data = json.loads(match.group(1))

        if total is None:  # only trust the count from the first page
            total = data.get("totalHits", 0)
        results = data.get("searchResults") or []

        for item in results:
            job = item.get("job") or {}
            url = job.get("url")
            if not url:
                continue
            yield {
                "title": job.get("title", ""),
                "location": ", ".join(
                    part for part in (job.get("primary_city"),
                                      job.get("primary_state")) if part),
                "posted": (job.get("open_date") or "")[:10],  # keep YYYY-MM-DD
                "job_id": job.get("ref") or str(job.get("id", "")),
                "url": url,
                "description": job.get("description") or "",
            }

        offset += board["page_size"]
        if not results or offset >= total:
            break
        time.sleep(PAGE_DELAY)


# Non-Workday sites get their own function, registered here.
SCRAPERS = {"workday": search_workday, "jsonp": search_jsonp}


def title_matches(title, role):
    """True if the title has every word of the role, allowing abbreviations.

    Only the first 5 letters of each word are compared, so
    "Coordinator" also matches "Coord".
    """
    title = title.lower()
    return all(word[:5] in title for word in role.lower().split())


def keyword_matches(job, keywords, session):
    """Return the keywords found as whole words in the job's description."""
    text = job.get("description")
    if text is None:  # Workday needs one extra request per job
        for attempt in range(1, MAX_ATTEMPTS + 1):
            time.sleep(SEARCH_DELAY)
            response = session.get(job["detail_url"], timeout=30)
            if response.status_code != 429 or attempt == MAX_ATTEMPTS:
                break
            time.sleep(10 * attempt)
        response.raise_for_status()
        text = response.json().get("jobPostingInfo", {}).get("jobDescription", "")
    # Strip HTML tags and collapse whitespace
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    text = " ".join(text.split()).lower()
    return [k for k in keywords
            if re.search(rf"(?<!\w){re.escape(k.lower())}(?!\w)", text)]


def search_board(key, roles, strict_titles, keywords=None):
    """Run every role search for one hospital. Returns (jobs, failures)."""
    board = HOSPITALS[key]
    rows, failures = [], []
    checked = {}  # url -> matched keywords, so each job is fetched once

    # One session per thread
    with requests.Session() as session:
        session.headers.update({"Accept": "application/json",
                                "User-Agent": "Mozilla/5.0 (personal job search)"})
        for i, role in enumerate(roles):
            if i:
                time.sleep(SEARCH_DELAY)  # spacing between searches
            print(f"{board['name']}: searching '{role}'...")
            kept = 0
            try:
                for job in SCRAPERS[board["type"]](board, role, session):
                    if strict_titles and not title_matches(job["title"], role):
                        continue
                    matched = []
                    if keywords:
                        url = job["url"]
                        if url not in checked:
                            checked[url] = keyword_matches(job, keywords, session)
                        matched = checked[url]
                        if not matched:
                            continue
                    rows.append({**job, "matched_keywords": ", ".join(matched), "hospital": board["name"],
                                 "role_searched": role,
                                 "date_pulled": date.today().isoformat()})
                    kept += 1
                print(f"{board['name']}: {kept} matching '{role}'")
            except (requests.RequestException, ValueError) as error:
                print(f"{board['name']}: FAILED '{role}': {error}")
                failures.append(f"{board['name']} ({role})")

    return rows, failures


def search_jobs(hospitals=None, roles=None, strict_titles=False,
                output_file="jobs.csv", keywords=None):
    """Search the chosen hospitals for the chosen role titles.

    hospitals: keys from HOSPITALS, e.g. ["mgb"], or "all".
               None also means all.
    roles: job titles to search for. None means DEFAULT_ROLES.
    strict_titles: drop results whose title doesn't match the role.
    output_file: CSV path, or None to skip writing a file.
    keywords: keep jobs whose description has any of these. Without
              roles, the keywords are also used as the search terms.

    Returns (jobs, failures): a list of job dicts, and a list of the
    searches that failed.
    """
    if isinstance(keywords, str):
        keywords = [keywords]
    if not roles:  # None or an empty list
        if keywords:
            roles, strict_titles = keywords, False
        else:
            roles = DEFAULT_ROLES
    # Accept a single string as well as a list
    if isinstance(hospitals, str):
        hospitals = [hospitals]
    if hospitals is None or "all" in hospitals:
        hospitals = list(HOSPITALS)
    if isinstance(roles, str):
        roles = [roles]

    unknown = [key for key in hospitals if key not in HOSPITALS]
    if unknown:
        raise ValueError(f"Unknown hospitals {unknown}. "
                         f"Choose from {['all', *HOSPITALS]}")

    found, failures = {}, []

    # One thread per hospital; each still paces its own requests
    with ThreadPoolExecutor(max_workers=max(1, len(hospitals))) as pool:
        results = pool.map(
            lambda key: search_board(key, roles, strict_titles, keywords),
            hospitals)
        for rows, failed in results:
            for job in rows:
                found.setdefault(job["url"], job)  # list each job once
            failures.extend(failed)

    jobs = sorted(found.values(), key=lambda j: (j["hospital"], j["title"]))

    if output_file:
        # utf-8-sig makes Excel read special characters correctly
        with open(output_file, "w", newline="", encoding="utf-8-sig") as file:
            writer = csv.DictWriter(file, fieldnames=FIELDS,
                                    extrasaction="ignore")
            writer.writeheader()
            writer.writerows(jobs)
        print(f"\nSaved {len(jobs)} jobs to {output_file}")

    return jobs, failures


def main():
    parser = argparse.ArgumentParser(description="Search hospital job boards.")
    parser.add_argument("--hospitals", nargs="+", choices=["all", *HOSPITALS])
    parser.add_argument("--roles", nargs="+")
    parser.add_argument("--keywords", nargs="+",
                        help="keep jobs whose description has any of these")
    parser.add_argument("--all-titles", action="store_true",
                        help="keep every result the job board returns")
    parser.add_argument("--output", default="jobs.csv")
    args = parser.parse_args()

    _, failures = search_jobs(args.hospitals, args.roles,
                              not args.all_titles, args.output,
                              args.keywords)
    if failures:
        raise SystemExit(f"Some searches failed: {', '.join(failures)}")


if __name__ == "__main__":
    main()