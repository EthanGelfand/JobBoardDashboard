from job_search import search_jobs

# jobs, failures = search_jobs(
#     hospitals=["mgb", "tufts"],
#     roles=["Clinical Research Coordinator", "Clinical Research Assistant"],
# )
jobs, failures = search_jobs("all", ["Clinical Research Coordinator"])