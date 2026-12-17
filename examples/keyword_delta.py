"""Technology keywords: which ones are moving between two snapshots.

Usage:
    python examples/ats_endpoints.py --out today.json stripe figma
    # ... next day ...
    python examples/ats_endpoints.py --out tomorrow.json stripe figma
    python examples/keyword_delta.py today.json tomorrow.json [--keywords llm,rust,k8s]

Counts whole-word occurrences in job titles (descriptions are large and slow),
reports the change per keyword, and shows how many newly opened roles carry it.
A keyword only counts when it appears as a whole word: "go" does not match
"algorithm".
"""

from __future__ import annotations

import json
import re
import sys

DEFAULT_KEYWORDS = [
    "ai", "llm", "genai", "rag", "ml", "machine learning", "data", "analytics",
    "snowflake", "dbt", "spark", "kafka", "python", "go", "rust", "java",
    "typescript", "react", "node", "kubernetes", "terraform", "aws", "gcp", "azure",
    "security", "platform", "infrastructure", "payments", "design", "growth",
    "experimentation", "salesforce", "workday",
]


def key(job: dict) -> str:
    """Same identity rule as diff_snapshots.py: ATS job ID + location."""
    return f"{job.get('id')}|{(job.get('location') or '').strip().lower()}"


def _pattern(keyword: str) -> re.Pattern:
    return re.compile(r"(?<![\w-])" + re.escape(keyword) + r"(?![\w-])", re.I)


def count(titles, keywords):
    return {k: sum(1 for t in titles if _pattern(k).search(t or "")) for k in keywords}


def keyword_delta(previous: dict, current: dict, keywords=None) -> list[dict]:
    keywords = keywords or DEFAULT_KEYWORDS
    rows = []
    for company, block in current.items():
        after = block.get("jobs") or []
        before = (previous.get(company, {}) or {}).get("jobs") or []
        before_by_key = {key(job): job for job in before}
        opened = [job for job in after if key(job) not in before_by_key]

        now = count([job.get("title") for job in after], keywords)
        then = count([job.get("title") for job in before], keywords)
        in_new = count([job.get("title") for job in opened], keywords)
        for keyword in keywords:
            delta = now[keyword] - then[keyword]
            if delta == 0 and not in_new[keyword]:
                continue
            rows.append(
                {
                    "company": company,
                    "keyword": keyword,
                    "openRoles": now[keyword],
                    "previousOpenRoles": then[keyword],
                    "delta": delta,
                    "inNewlyOpenedRoles": in_new[keyword],
                }
            )
    rows.sort(key=lambda row: (row["company"], -row["delta"], -row["inNewlyOpenedRoles"], row["keyword"]))
    return rows


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    keywords = DEFAULT_KEYWORDS
    if "--keywords" in argv:
        keywords = [k.strip() for k in argv[argv.index("--keywords") + 1].split(",") if k.strip()]
        args = [a for a in args if a != argv[argv.index("--keywords") + 1]]
    if len(args) != 2:
        raise SystemExit(__doc__)
    with open(args[0], encoding="utf-8") as handle:
        previous = json.load(handle)
    with open(args[1], encoding="utf-8") as handle:
        current = json.load(handle)

    rows = keyword_delta(previous, current, keywords)
    company = None
    for row in rows:
        if row["company"] != company:
            company = row["company"]
            print(f"\n{company}")
            print(f"  {'keyword':<18}{'now':>5}{'before':>8}{'delta':>7}{'in new':>8}")
        print(
            f"  {row['keyword']:<18}{row['openRoles']:>5}{row['previousOpenRoles']:>8}"
            f"{row['delta']:>+7}{row['inNewlyOpenedRoles']:>8}"
        )
    if not rows:
        print("no keyword changes")
    return rows


if __name__ == "__main__":
    main(sys.argv[1:])
