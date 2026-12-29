# collections-signal

A small proof of concept built for my application to Acclaim's Go-to-Market Engineer / GTM Operations role.

The job post asks for one framework covering "how a signal is caught, how ... an account is qualified and routed,
how AI agents prepare the work, and where a person steps in." This is that chain, end to end, on public data, for
the market Acclaim's North America team sells into: US credit unions and their collections workload.

**Live report:** https://collections-signal.hdaguerre.workers.dev

![The report for the quarter ending September 2026](docs/report.png)

## The chain

| Step | What happens | Where |
|---|---|---|
| Signal | The NCUA 5300 Call Report, the quarterly filing of every federally insured US credit union, against the same quarter a year earlier | `ncua.py` |
| Account | Each credit union is keyed by its NCUA charter number; a HubSpot company is found by it on every rerun | `hubspot.py` |
| Qualify | Fit and timing rules in code, with a written reason for every point | `signals.py` |
| AI prepares the work | Claude (Haiku, through OpenRouter) writes three lines per account: why now, an opener, a discovery question | `brief.py` |
| Check | Code rejects any brief with a number that isn't in the filing, or with markup or links, and falls back to a template | `brief.py` |
| Route | Tier A: a call task for the territory owner. Tier B: a review task, and a person decides | `routing.py`, `routing.json` |
| Show | A one-page report a revenue leader can open from a link: each account opens to its brief, why it scored, and the HubSpot task the rep gets. HTML and CSS only, no scripts | `report.py` |

## The rules

**Fit:** 50,000+ members and 250+ loans two or more months late. Below that, collections calls are not a team's
daily work.

**Timing, one point each** (cutoffs sit near the top quartile of the credit unions that pass fit):

- delinquency rate up 0.10+ percentage points on a year earlier
- 1.0%+ of loans one to two months late: the early-stage calls that still cure a loan
- net charge-offs at 0.75%+ of loans, annualized
- 1,000+ loans two or more months late

**Tiers:** 3+ points is A, 1-2 is B, 0 is not written anywhere.

Quarter ending September 2026: 4,271 credit unions filed, 306 pass fit, 72 are tier A and 234 tier B.

## Choices I made, and why

- **The model reports, code decides.** Scores, tiers and routing are rules a seller can read. The model only writes
  the brief, and the brief is checked: all 25 briefs in the September run passed the number check on the first
  try.
- **A person steps in on the middle tier.** Tier B accounts aren't sent to a rep; they go to a reviewer with the
  reasons attached. That's where judgment beats a cutoff.
- **Enrichment spend follows the tier.** Contacts (Clay or similar) would run on the 72 tier A accounts, not 4,271.
- **Checked by hand.** Hughes FCU shows 6.77% of loans one to two months late, which looked wrong. The raw filing
  has $131.5M (account 020B) on $1.94B of loans (025B): it is right.
- **Reruns are safe.** Companies are upserted by charter number, and a task is created once per account per
  quarter.
- **CFPB complaints were the second signal I wanted**, by institution and product (debt collection). Their API
  refused requests from my machine, so this version is NCUA only.

## What it can't see

The call report has nothing on call centers, vendors, or how a credit union collects today. Those are the first
questions on the call, and the brief's question is written to open them. Banks, lenders and collection agencies
aren't in this data; FDIC call reports would be the next source for banks.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m collections_signal --dry-run --no-llm   # report only, template briefs
cp .env.example .env                                                       # HUBSPOT_TOKEN, OPENROUTER_API_KEY
PYTHONPATH=src .venv/bin/python -m collections_signal --dry-run            # model briefs, nothing sent
PYTHONPATH=src .venv/bin/python -m collections_signal                      # companies and tasks in HubSpot
PYTHONPATH=src .venv/bin/python -m pytest -q
```

The first run downloads two quarterly zips from ncua.gov (about 8 MB each) into `data/`. Owners go in
`routing.json`, or `routing.local.json` (git-ignored) for real emails.

## Status

13 tests pass. Report run on real data for the quarter ending September 2026, deployed as a static page. HubSpot write:
run on 2026-12-29 against a live test portal. The first run created 13 company properties, 24 companies (one already
existed and was updated) and 25 call tasks, each assigned to its territory owner and associated with its company. A
second run updated the 25 companies and created no tasks. The top 25 are all tier A, so the review path (tier B) is
covered by tests, not by this run. The tasks were then recreated once from the same run that built the live page, so
each task's body matches the "HubSpot task" tab of its row.

![The 25 call tasks in the HubSpot test portal, each associated with its credit union](docs/hubspot-tasks.png)

Built with Claude Code. I chose the signals, the cutoffs and the routing, and checked the output against the raw
filings.
