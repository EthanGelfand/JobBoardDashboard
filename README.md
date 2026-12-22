# Hospital Job Board

Searches hospital job boards (Workday sites) for research and clinical roles, saves the results as a CSV for Excel, and publishes a searchable web page with GitHub Pages. A GitHub Actions workflow runs the search every morning at 9 AM Eastern.

Live page: https://ethangelfand.github.io/JobBoardDashboard/
Repository: https://github.com/EthanGelfand/JobBoardDashboard

## Project layout

```
JobBoardDashboard/
├── .gitignore                          # keeps virtual environments and local output out of Git
├── job_search.py                       # search engine (search_jobs function)
├── job_search_runner.py                # reads settings, writes CSV and JSON
├── requirements.txt                    # Python dependencies
├── docs/
│   ├── index.html                      # web page (served by GitHub Pages)
│   └── jobs_latest.json                # latest results, updated by the bot
└── .github/workflows/job_search.yml    # daily GitHub Actions schedule
```

## Using the web page

No terminal is needed. Open the live page to:

- See the total number of jobs, the number of hospitals with matches, and how many jobs match the current filters.
- Search by title, location, job ID, or hospital.
- Filter by hospital or role, and sort by hospital, title, or location.
- Click a job title to open the posting on the hospital's site.
- Download the filtered results as a CSV file that opens directly in Excel.
- Switch to dark mode automatically if your device uses it.

The page updates after each scheduled run. If some hospital searches failed, a yellow warning shows which ones.

## Setup

Requires Python 3.12 or newer.

macOS and Linux:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Windows PowerShell:
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Always install with `python -m pip` so the packages go into the Python that runs the script.

## Running a search locally

You can use `job_search.py` directly from Python:

```python
from job_search import search_jobs

jobs, failures = search_jobs(
    hospitals=["mgb", "tufts"],
    roles=["Clinical Research Coordinator", "Clinical Research Assistant"],
)
```

Or run the wrapper, which reads its settings from environment variables. Run it from the project root, not from inside `docs/`.

macOS and Linux:
```bash
HOSPITALS=mgb,tufts ROLES="Research Assistant" CSV_DIR=output PAGE_DIR=docs python job_search_runner.py
```

Windows PowerShell:
```powershell
$env:HOSPITALS="mgb"; $env:ROLES="Research Assistant"; $env:CSV_DIR="output"; $env:PAGE_DIR="docs"
python job_search_runner.py
```

### Settings

| Variable | Default | Meaning |
|---|---|---|
| `HOSPITALS` | `all` | Comma-separated keys, such as `mgb,tufts`, or `all` |
| `ROLES` | Clinical Research Coordinator | Comma-separated job titles |
| `STRICT_TITLES` | `true` | Set to `false` to keep every result the board returns |
| `CSV_DIR` | `output` | Where timestamped CSV files are saved |
| `PAGE_DIR` | `docs` | Where `jobs_latest.json` is saved for the web page |

### Hospital keys

`mgb`, `tufts`, `bmc`, `southshore`, `bilh`, `danafarber`

To add a hospital, copy an entry in the `HOSPITALS` dictionary in `job_search.py`.

## Output

- `output/jobs_YYYYMMDD_HHMM.csv`: full results, opens in Excel. Not committed to Git.
- `docs/jobs_latest.json`: the data the web page reads. Committed by the scheduled workflow.

## Testing locally

Test the search and the web page on your computer before pushing changes.

1. Activate your virtual environment and run a small search from the project root. One hospital keeps the test quick.

   ```powershell
   .venv\Scripts\Activate.ps1
   $env:HOSPITALS="mgb"; $env:ROLES="Clinical Research Coordinator"; $env:CSV_DIR="output"; $env:PAGE_DIR="docs"
   python job_search_runner.py
   ```

2. Confirm that `docs/jobs_latest.json` was written.

3. Serve the `docs` folder and open the page:

   ```powershell
   cd docs
   python -m http.server 8000
   ```

   Open http://localhost:8000 and press Ctrl+C to stop the server when you're done.

4. Restore the committed data file so your test results don't get committed:

   ```powershell
   cd ..
   git checkout -- docs/jobs_latest.json
   ```

The page loads its data with `fetch`, so it has to be served over HTTP. Opening `index.html` directly from disk won't show the results.

## GitHub Actions

The workflow `.github/workflows/job_search.yml` does the following:

1. Runs at 13:00 and 14:00 UTC each day. Only the run that falls at 9 AM Eastern continues, so the schedule follows daylight saving time.
2. Installs dependencies and runs the search.
3. Uploads the CSVs as a run artifact (kept for 90 days by default).
4. Commits `docs/` back to the repository, even if some searches failed.

To run a search manually, open the **Actions** tab, choose **Daily hospital job search**, and click **Run workflow**. Manual runs skip the 9 AM check. The "Run a search now" link on the web page opens this same page, and it requires a GitHub login with access to the repository.

## Publishing with GitHub Pages

1. Go to **Settings → Pages**.
2. Under **Build and deployment**, set **Source** to **Deploy from a branch**.
3. Choose the main branch and the **/docs** folder, then click **Save**.

The page is public, so anyone with the link can see the job list. Only people with repository access can start a manual run.

## Notes and limitations

- The Workday endpoints are internal APIs that the hospitals don't document. They can change without notice. Check the `FAILED` messages in the logs first if results stop appearing.
- The web page is static. It can't start a search by itself, so searches run on the daily schedule or through a manual GitHub run.
- Scheduled GitHub runs can start several minutes late.
- GitHub pauses scheduled workflows in public repositories after 60 days without commits. Push a small change or re-enable the workflow if the runs stop.
- Check each hospital's terms of use, and keep the schedule modest.

## Troubleshooting

- `ModuleNotFoundError: requests`: the virtual environment isn't active, or dependencies were installed into a different Python. Activate `.venv` and run `python -m pip install -r requirements.txt`.
- The page says "Could not load the latest results": `docs/jobs_latest.json` is missing. Run the wrapper once locally, or check that the workflow has committed the file.
- Zero matches: the board may use different titles. Try `STRICT_TITLES=false` to see everything it returns.
- `FAILED` messages: the site may have changed, or it may be blocking requests.