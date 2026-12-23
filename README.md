# Hospital Job Board

Searches hospital job boards (Workday sites) for research and clinical roles, shows the results in a searchable web page, and exports them to Excel. Searches run on your own computer from a local server, and you start them with a button on the page.

## Getting started (Windows)

1. Install Python 3.12 or newer from https://www.python.org/downloads/. On the first screen of the installer, check **Add python.exe to PATH**.
2. Clone this repository.
3. Double-click `setup.bat`. This runs once and installs everything the job board needs.
4. Double-click `start_job_board.bat`. Your browser opens the job board at http://127.0.0.1:5000.
5. Choose hospitals and job titles, then click **Run search**.

Close the `start_job_board` window to stop the server. The job board only works while that window is open, because searches run from your own computer.

## Project layout

```
JobBoardDashboard/
├── setup.bat                 # one-time setup: checks Python, creates .venv, installs packages
├── start_job_board.bat       # double-click to start the server and open the page
├── server.py                 # local web server; runs searches when you click Run search
├── job_search.py             # search engine (search_jobs function)
├── job_search_runner.py      # command-line runner that writes CSV and JSON
├── requirements.txt          # Python dependencies
├── docs/
│   ├── index.html            # the web page
│   └── jobs_latest.json      # latest results, written by the server or runner
├── .gitignore
└── README.md
```

## Using the job board

- Pick one or more hospitals, enter job titles separated by commas, and click **Run search**. A search can take a few minutes.
- The table, counts, and "Last updated" time refresh when the search finishes. Times are shown in Eastern time.
- Search by title, location, job ID, or hospital.
- Filter by hospital or role, and sort by newest posted, hospital, title, or location.
- Click a job title to open the posting on the hospital's site.
- Download the filtered results as a CSV file that opens directly in Excel.

If some hospital searches fail, a yellow warning lists them. The page keeps the last good results when every search is blocked.

## Adding job titles and hospitals

- Titles: type more than one, separated by commas, such as `Clinical Research Coordinator, Clinical Research Assistant`. Up to 5 titles per search.
- Hospitals: the list comes from the `HOSPITALS` dictionary in `job_search.py`. To add one, copy an entry and fill in the Workday `host`, `tenant`, and `site` from the careers URL.

Current hospital keys: `mgb`, `tufts`, `bmc`, `southshore`, `bilh`, `danafarber`.

## Command-line use (optional)

From the project root, with the environment active:

```powershell
$env:HOSPITALS="mgb"; $env:ROLES="Clinical Research Coordinator"; $env:CSV_DIR="output"; $env:PAGE_DIR="docs"
python job_search_runner.py
```

Settings:

| Variable | Default | Meaning |
|---|---|---|
| `HOSPITALS` | `all` | Comma-separated keys, such as `mgb,tufts`, or `all` |
| `ROLES` | Clinical Research Coordinator | Comma-separated job titles |
| `STRICT_TITLES` | `true` | Set to `false` to keep every result the board returns |
| `CSV_DIR` | `output` | Where timestamped CSV files are saved |
| `PAGE_DIR` | `docs` | Where `jobs_latest.json` is saved |

## Output

- `output/jobs_YYYYMMDD_HHMM.csv`: full results for Excel. Stays on your computer.
- `docs/jobs_latest.json`: the data the web page reads. Stays on your computer unless you choose to commit it.

## Troubleshooting

- **Python was not found:** reinstall Python and check **Add python.exe to PATH**, then run `setup.bat` again.
- **Package installation failed:** read the messages in the setup window. Run `setup.bat` again after fixing the problem, such as a lost internet connection.
- **The page can't load results:** `docs/jobs_latest.json` doesn't exist yet. Run one search from the page.
- **The Run search button shows an error:** make sure `start_job_board.bat` is running. The page only works through that server.
- **"A search is already running":** wait for the current search to finish.
- **Zero matches:** the board may use different titles. Try a broader title, or turn off **Only keep titles that match**.
- **`FAILED` messages (for example, 429 Too Many Requests):** the hospital site is limiting requests. Wait a few hours and search again, and try fewer hospitals or titles per run.

## Notes and limitations

- The Workday endpoints are internal APIs that the hospitals don't document. They can change without notice.
- Check each hospital's terms of use, and keep searches reasonable.
- Each user's searches come from their own internet connection.
- The server listens only on `127.0.0.1`, so only your computer can reach it.