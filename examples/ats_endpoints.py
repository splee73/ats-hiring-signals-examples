"""Public ATS job-board endpoints in one normalised shape.

Usage:
    python examples/ats_endpoints.py stripe figma linear
    python examples/ats_endpoints.py --out snapshot.json stripe figma

Each company is a domain (stripe.com), a domain label (stripe) or an explicit
provider:token pair (workday:salesforce.wd12.External_Career_Site).

No API key, cookie or browser: these are the endpoints the ATS publishes for
the company's own careers page.
"""

from __future__ import annotations

import datetime as dt
import json
import re
import sys

import requests

TIMEOUT = 30
UA = "ats-hiring-signals-examples/1.0 (+https://github.com/splee73/ats-hiring-signals-examples)"


def _get(url, **kwargs):
    response = requests.get(url, headers={"User-Agent": UA}, timeout=TIMEOUT, **kwargs)
    response.raise_for_status()
    return response.json()


def _clean_department(value):
    """Greenhouse puts an internal code in front of department names ('1185 Account Executives')."""
    if not value:
        return value
    return re.sub(r"^\d{2,5}[\s.\-–_]*", "", str(value)).strip() or value


def _iso(value):
    """Epoch ms, ISO string or None -> ISO-8601 UTC string."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)) or str(value).isdigit():
        number = int(value)
        # Workday style seconds vs Lever style milliseconds.
        seconds = number / 1000 if number > 10_000_000_000 else number
        return dt.datetime.fromtimestamp(seconds, dt.timezone.utc).isoformat().replace("+00:00", "Z")
    match = re.match(r"^(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2}(?::\d{2})?))?", str(value))
    if not match:
        return None
    return f"{match.group(1)}T{match.group(2) or '00:00:00'}Z"


def greenhouse(token):
    data = _get(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs", params={"content": "false"})
    # The list endpoint carries no department; one small call adds it.
    departments = {}
    try:
        for department in _get(f"https://boards-api.greenhouse.io/v1/boards/{token}/departments").get("departments", []):
            for job in department.get("jobs") or []:
                departments[str(job.get("id"))] = department.get("name")
    except requests.RequestException:
        pass
    for job in data.get("jobs", []):
        job_id = str(job.get("id"))
        yield {
            "id": job_id,
            "title": job.get("title"),
            "department": _clean_department(departments.get(job_id)),
            "location": (job.get("location") or {}).get("name"),
            "postedAt": _iso(job.get("first_published") or job.get("updated_at")),
            "url": job.get("absolute_url"),
        }


def lever(token):
    for job in _get(f"https://api.lever.co/v0/postings/{token}", params={"mode": "json"}):
        categories = job.get("categories") or {}
        yield {
            "id": job.get("id"),
            "title": job.get("text"),
            "department": categories.get("department"),
            "location": categories.get("location"),
            "postedAt": _iso(job.get("createdAt")),
            "url": job.get("hostedUrl"),
        }


def ashby(token):
    data = _get(f"https://api.ashbyhq.com/posting-api/job-board/{token}", params={"includeCompensation": "true"})
    for job in data.get("jobs", []):
        yield {
            "id": job.get("id"),
            "title": job.get("title"),
            "department": job.get("department"),
            "location": job.get("location"),
            "postedAt": _iso(job.get("publishedAt") or job.get("updatedAt")),
            "url": job.get("jobUrl"),
        }


def workday(token):
    """token = tenant.wdN.SiteName, e.g. salesforce.wd12.External_Career_Site"""
    tenant, host, site = token.split(".", 2)
    cxs = f"https://{tenant}.{host}.myworkdayjobs.com/wday/cxs/{tenant}/{site}"
    offset = 0
    while True:
        response = requests.post(
            f"{cxs}/jobs",
            json={"appliedFacets": {}, "limit": 20, "offset": offset, "searchText": ""},
            headers={"User-Agent": UA},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()
        postings = data.get("jobPostings") or []
        if not postings:
            return
        for job in postings:
            path = job.get("externalPath") or ""
            yield {
                "id": path,
                "title": job.get("title"),
                "department": None,
                "location": job.get("locationsText"),
                "postedAt": _relative_date(job.get("postedOn")),
                "url": f"https://{tenant}.{host}.myworkdayjobs.com/en-US/{site}{path}",
            }
        offset += 20
        if offset >= (data.get("total") or 0):
            return


def smartrecruiters(token):
    offset = 0
    while True:
        data = _get(
            f"https://api.smartrecruiters.com/v1/companies/{token}/postings",
            params={"limit": 100, "offset": offset},
        )
        content = data.get("content") or []
        if not content:
            return
        for job in content:
            location = job.get("location") or {}
            yield {
                "id": str(job.get("id")),
                "title": job.get("name"),
                "department": (job.get("department") or {}).get("label"),
                "location": ", ".join(p for p in [location.get("city"), location.get("country")] if p) or None,
                "postedAt": _iso(job.get("releasedDate")),
                "url": f"https://jobs.smartrecruiters.com/{token}/{job.get('id')}",
            }
        offset += 100
        if offset >= (data.get("totalFound") or 0):
            return


def workable(token):
    data = _get(f"https://apply.workable.com/api/v1/widget/accounts/{token}", params={"details": "true"})
    for job in data.get("jobs", []):
        location = job.get("location") or {}
        yield {
            "id": job.get("shortcode") or str(job.get("id")),
            "title": job.get("title"),
            "department": job.get("department"),
            "location": location.get("location_str") or location.get("city"),
            "postedAt": _iso(job.get("published_on") or job.get("created_at")),
            "url": job.get("url"),
        }


def personio(token):
    data = _get(f"https://{token}.jobs.personio.de/search.json")
    for job in data:
        yield {
            "id": str(job.get("id")),
            "title": job.get("name"),
            "department": job.get("department"),
            "location": job.get("office"),
            "postedAt": _iso(job.get("createdAt")),
            "url": job.get("url"),
        }


def bamboohr(token):
    data = _get(f"https://{token}.bamboohr.com/careers/list")
    for job in data.get("result", []):
        location = job.get("location") or {}
        yield {
            "id": str(job.get("id")),
            "title": job.get("jobOpeningName"),
            "department": job.get("departmentLabel"),
            "location": ", ".join(p for p in [location.get("city"), location.get("state")] if p) or None,
            "postedAt": None,  # not in the list response
            "url": f"https://{token}.bamboohr.com/careers/{job.get('id')}",
        }


def _relative_date(value):
    """Workday returns 'Posted 3 Days Ago'."""
    if not value:
        return None
    match = re.search(r"(\d+)\s*(day|hour|week|month)", value, re.I)
    if not match:
        return _iso(value)
    amount, unit = int(match.group(1)), match.group(2).lower()
    delta = {
        "hour": dt.timedelta(hours=amount),
        "day": dt.timedelta(days=amount),
        "week": dt.timedelta(weeks=amount),
        "month": dt.timedelta(days=30 * amount),
    }[unit]
    return (dt.datetime.now(dt.timezone.utc) - delta).isoformat().replace("+00:00", "Z")


FETCHERS = {
    "greenhouse": greenhouse,
    "lever": lever,
    "ashby": ashby,
    "workday": workday,
    "smartrecruiters": smartrecruiters,
    "workable": workable,
    "personio": personio,
    "bamboohr": bamboohr,
}


def detect_and_fetch(company: str):
    """Try the cheap probes in order; return (provider, token, jobs)."""
    if ":" in company:
        provider, token = company.split(":", 1)
        return provider, token, list(FETCHERS[provider](token))
    label = company.split(".")[0].lower()
    probes = [
        ("greenhouse", lambda: _get(f"https://boards-api.greenhouse.io/v1/boards/{label}/jobs?content=false").get("jobs")),
        ("lever", lambda: _get(f"https://api.lever.co/v0/postings/{label}?mode=json")),
        ("ashby", lambda: _get(f"https://api.ashbyhq.com/posting-api/job-board/{label}").get("jobs")),
        ("workable", lambda: _get(f"https://apply.workable.com/api/v1/widget/accounts/{label}").get("jobs")),
    ]
    for provider, probe in probes:
        try:
            if probe():
                return provider, label, list(FETCHERS[provider](label))
        except (requests.RequestException, ValueError):
            continue
    raise SystemExit(f"could not detect an ATS for {company!r}; pass provider:token explicitly")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    out = None
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
        args = [a for a in args if a != out]
    snapshot = {}
    for company in args:
        provider, token, jobs = detect_and_fetch(company)
        snapshot[company] = {"provider": provider, "token": token, "jobs": jobs}
        print(f"{company}: {len(jobs)} open roles via {provider}", file=sys.stderr)
    text = json.dumps(snapshot, indent=2, ensure_ascii=False)
    if out:
        with open(out, "w", encoding="utf-8") as handle:
            handle.write(text)
        print(f"wrote {out}", file=sys.stderr)
    else:
        print(text)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1:])
