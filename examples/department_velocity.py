"""Hiring pace per department from a snapshot.

Usage:
    python examples/department_velocity.py snapshot.json [--window 30]
"""

from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import sys


def parse(value):
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def department_velocity(jobs, now=None, window_days=30):
    now = now or dt.datetime.now(dt.timezone.utc)
    groups = {}
    for job in jobs:
        label = re.sub(r"^\d{2,5}[\s.\-–_]*", "", (job.get("department") or "").split(" / ")[0]).strip() or "Unspecified"
        bucket = groups.setdefault(label, {"openRoles": 0, "newRoles": 0, "ages": []})
        bucket["openRoles"] += 1
        posted = parse(job.get("postedAt"))
        if not posted:
            continue
        age = (now - posted).days
        bucket["ages"].append(age)
        if age <= window_days:
            bucket["newRoles"] += 1
    rows = []
    for label, bucket in groups.items():
        rows.append(
            {
                "department": label,
                "openRoles": bucket["openRoles"],
                "newRoles": bucket["newRoles"],
                "medianDaysOpen": statistics.median(bucket["ages"]) if bucket["ages"] else None,
            }
        )
    rows.sort(key=lambda row: (-row["newRoles"], -row["openRoles"], row["department"]))
    return rows


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    window = 30
    if "--window" in argv:
        window = int(argv[argv.index("--window") + 1])
        argv = [a for a in argv if a != "--window" and a != str(window)]
    with open(argv[0], encoding="utf-8") as handle:
        snapshot = json.load(handle)

    for company, block in snapshot.items():
        jobs = block.get("jobs") if isinstance(block, dict) else block
        rows = department_velocity(jobs or [], window_days=window)
        total = sum(row["openRoles"] for row in rows)
        new = sum(row["newRoles"] for row in rows)
        print(f"\n{company}: {total} open roles, {new} opened in the last {window} days")
        for row in rows:
            median = "n/a" if row["medianDaysOpen"] is None else f"{row['medianDaysOpen']:.0f}d"
            print(f"  {row['department']:<32} open {row['openRoles']:>3}  new {row['newRoles']:>3}  median open {median}")


if __name__ == "__main__":
    main(sys.argv[1:])
