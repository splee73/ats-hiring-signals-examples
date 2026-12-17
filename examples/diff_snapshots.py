"""Diff two snapshots of a company's job board: what opened, what closed.

Usage:
    python examples/ats_endpoints.py --out today.json stripe figma
    # ... next day ...
    python examples/ats_endpoints.py --out tomorrow.json stripe figma
    python examples/diff_snapshots.py today.json tomorrow.json
"""

from __future__ import annotations

import json
import sys


def key(job: dict) -> str:
    """Stable identity for a role.

    ATS job IDs are stable; titles are not (a retitled role would look like a
    close plus an open). When one requisition is posted in several locations the
    board usually repeats the same ID, so the location is part of the key.
    """
    return f"{job.get('id')}|{(job.get('location') or '').strip().lower()}"


def diff(previous: dict, current: dict) -> dict:
    new, closed = [], []
    for company, block in current.items():
        before = {key(job): job for job in (previous.get(company, {}).get("jobs") or [])}
        after = {key(job): job for job in (block.get("jobs") or [])}
        new.extend({**after[k], "company": company, "change": "opened"} for k in after.keys() - before.keys())
        closed.extend({**before[k], "company": company, "change": "closed"} for k in before.keys() - after.keys())
    return {"new": new, "closed": closed}


def main(argv):
    if len(argv) != 2:
        raise SystemExit(__doc__)
    with open(argv[0], encoding="utf-8") as handle:
        previous = json.load(handle)
    with open(argv[1], encoding="utf-8") as handle:
        current = json.load(handle)

    result = diff(previous, current)
    for label in ("new", "closed"):
        rows = result[label]
        print(f"\n{label.upper()} ({len(rows)})")
        for row in rows:
            print(f"  [{row['company']}] {row['title']} — {row.get('department') or 'Unspecified'} ({row.get('location')})")
    return result


if __name__ == "__main__":
    main(sys.argv[1:])
