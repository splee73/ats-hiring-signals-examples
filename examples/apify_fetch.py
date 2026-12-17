"""Run the hosted Actor and read the results — one HTTP call, no SDK.

Usage:
    export APIFY_API_TOKEN=...
    python examples/apify_fetch.py stripe figma
    python examples/apify_fetch.py --new-only stripe figma
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request

ACTOR = "splee73~company-jobs-api"
RUN_SYNC = f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items"


def run(companies, new_only=False, posted_within_days=None):
    token = os.environ.get("APIFY_API_TOKEN")
    if not token:
        raise SystemExit("set APIFY_API_TOKEN first (console.apify.com → Settings → API tokens)")
    payload = {"companies": companies, "maxJobsPerCompany": 500}
    if new_only:
        # Only roles that were not open in this Actor's previous run (per company).
        payload["newOnly"] = True
    if posted_within_days:
        payload["postedWithinDays"] = posted_within_days
    request = urllib.request.Request(
        f"{RUN_SYNC}?token={token}",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=600) as response:
        return json.load(response)


def main(argv):
    new_only = "--new-only" in argv
    companies = [a for a in argv if not a.startswith("--")]
    if not companies:
        raise SystemExit(__doc__)
    jobs = run(companies, new_only=new_only)
    print(f"{len(jobs)} jobs")
    for job in jobs[:10]:
        print(f"  {job.get('company')} · {job.get('title')} · {job.get('department')} · {job.get('postedAt')}")


if __name__ == "__main__":
    main(sys.argv[1:])
