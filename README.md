# ATS hiring signals — examples for Apify Actors + MCP

Turn public applicant-tracking-system (ATS) job boards into hiring signals. The useful part is not the job list; it is **what changed since the last check**: which roles closed, which opened, and which technology keywords are moving in the new ones.

These examples read the public endpoints behind a company's careers page — Greenhouse, Lever, Ashby, **Workday**, SmartRecruiters, Workable, Personio, BambooHR — normalise them into one record shape, and diff two snapshots using stable IDs.

## The signal: a diff, not a list

Two consecutive daily checks of one company's board (output of the hosted [ATS Hiring Signals Monitor](https://apify.com/splee73/ats-hiring-signals-monitor); shape as returned, values illustrative):

```text
CLOSED (2)
  Staff Product Designer, Design Systems — Design (San Francisco, CA) — open 41 days before it disappeared
  Recruiting Coordinator — People (Remote, US) — open 12 days

OPENED (3)
  Senior ML Engineer, Search — Engineering (New York, NY)
  Product Designer, Growth — Design (San Francisco, CA)
  GTM Engineer — Sales (Remote, US)

KEYWORDS in newly opened roles
  llm               +3   (12 open roles, up from 9)
  rust              +1
  experimentation   +1

DEPARTMENT PACE (30d)
  Engineering   open  88   opened  6   closed  2   net  +4   median days open  35
  Design        open  14   opened  3   closed  1   net  +2   median days open  28
  Sales         open  41   opened  2   closed  3   net  -1   median days open  52
```

A role that disappears before its backfill is posted, a department that stops opening roles, `llm` climbing into titles that used to say "backend" — those are the signals, and they are all in the delta rather than the board.

## Cost

A daily check of one company costs **$0.0015** — one company check per run, plus $0.001 for each changed role in the output, with a near-free start event. A daily watch of 20 companies costs about **$0.03 a day** when little moves, and only the changes reach your inbox, webhook or MCP client.

## Files

| Path | What it is |
|---|---|
| `examples/ats_endpoints.py` | the public endpoints behind 8 ATSs, each normalised to one record shape |
| `examples/diff_snapshots.py` | diff two snapshots (new roles / closed roles) with stable IDs |
| `examples/department_velocity.py` | hiring pace per department: open roles, roles opened in 7/30 days, median days open |
| `examples/keyword_delta.py` | technology keywords in newly opened roles vs the previous snapshot |
| `examples/apify_fetch.py` | the same job done by a hosted Actor, one HTTP call |
| `mcp.json` | connect the Actors to Claude, Cursor, VS Code or any MCP client |
| `n8n/ats-hiring-signals.workflow.json` | a daily "new roles" digest workflow for n8n |

No API key is needed for the ATS endpoints themselves: they are public, unauthenticated job-board APIs. Only the hosted Actors need an Apify token.

## Quick start

```bash
git clone https://github.com/splee73/ats-hiring-signals-examples
cd ats-hiring-signals-examples
pip install requests

python examples/ats_endpoints.py stripe figma linear
python examples/department_velocity.py snapshot.json    # after saving a snapshot
```

Save a snapshot and diff it later:

```bash
python examples/ats_endpoints.py --out snapshot-today.json stripe figma
# (next day)
python examples/ats_endpoints.py --out snapshot-tomorrow.json stripe figma
python examples/diff_snapshots.py snapshot-today.json snapshot-tomorrow.json
python examples/keyword_delta.py  snapshot-today.json snapshot-tomorrow.json
```

## Using the hosted Actors

```bash
curl -s -X POST \
  "https://api.apify.com/v2/acts/splee73~ats-hiring-signals-monitor/run-sync-get-dataset-items?token=$APIFY_API_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"companies": ["stripe.com", "figma.com"]}'
```

- [ATS Hiring Signals Monitor](https://apify.com/splee73/ats-hiring-signals-monitor) — what changed between runs: new roles, closed roles, department pace, rising tech keywords. $0.0015 per company check + $0.001 per changed role.
- [Company Jobs API](https://apify.com/splee73/company-jobs-api) — every open role from 8 ATSs, auto-detected from a domain or career URL. Monitor mode (`newOnly`) and a department hiring-velocity summary. $1.50 per 1,000 jobs.

Both work as a plain API, on an Apify schedule, or as tools inside an AI client (below).

## MCP

`mcp.json` holds the client configuration:

```json
{
  "mcpServers": {
    "apify-hiring-signals": {
      "url": "https://mcp.apify.com?tools=splee73/ats-hiring-signals-monitor",
      "headers": { "Authorization": "Bearer <APIFY_API_TOKEN>" }
    }
  }
}
```

The Apify MCP server exposes each Actor as a tool (`splee73--ats-hiring-signals-monitor`, `splee73--company-jobs-api`), so an AI client can call it directly: "which roles did Figma close this month, and what is Sales hiring pace?"

## Notes from running this in production

- **Use the real posting date.** Greenhouse's `updated_at` changes on every edit; `first_published` is when the role opened. Using the wrong field made one board look like it had opened 40 roles in 30 days when the true number was 13.
- **Greenhouse's list endpoint has no department** unless you request `content=true` (which also returns every description). The `/departments` endpoint is the cheap way to map job IDs to departments.
- **Key roles by ATS ID, not by title**, and include the location when one requisition is posted in several cities — otherwise a retitled role reads as one closure plus one opening.
- **Mark the first run as a baseline.** Otherwise "new roles" is the whole board.
- **Closed roles are inferred from disappearance**, so only update a company's snapshot when its fetch actually succeeded; a truncated or failed fetch otherwise looks like mass layoffs.
- **Be polite:** one request at a time per host, retry 429/5xx with backoff, cache the company → ATS mapping.

## License

MIT
