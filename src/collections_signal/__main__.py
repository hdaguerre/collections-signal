"""collections-signal: score every US credit union on collections need, brief the top ones, route them in HubSpot.

    python -m collections_signal --quarter 2026-09 --top 25 --dry-run --no-llm
"""
import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from . import brief, ncua, report, signals
from .routing import Routing

ROOT = Path(__file__).resolve().parents[2]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="collections_signal")
    ap.add_argument("--quarter", default="2026-09")
    ap.add_argument("--top", type=int, default=25, help="accounts to brief, write and show (default 25)")
    ap.add_argument("--dry-run", action="store_true", help="report only, nothing sent to HubSpot")
    ap.add_argument("--no-llm", action="store_true", help="template briefs, no model calls")
    local = ROOT / "routing.local.json"  # real owner emails, kept out of git
    ap.add_argument("--routing", type=Path, default=local if local.exists() else ROOT / "routing.json")
    ap.add_argument("--out", type=Path, default=ROOT / "site" / "index.html")
    args = ap.parse_args(argv)
    if not 1 <= args.top <= 100:
        ap.error("--top must be between 1 and 100")
    load_dotenv(ROOT / ".env")

    quarter = ncua.check_quarter(args.quarter)
    current = ncua.load(ncua.fetch(quarter, ROOT / "data"))
    prior = ncua.load(ncua.fetch(ncua.prior_year(quarter), ROOT / "data"))
    scored = signals.accounts(signals.table(current, prior, int(quarter[-2:])))
    top = scored[: args.top]
    routing = Routing.from_file(args.routing)

    key, model = os.getenv("OPENROUTER_API_KEY"), os.getenv("MODEL", "anthropic/claude-haiku-5.5")
    use_llm = not args.no_llm
    if use_llm and not key:
        sys.exit("OPENROUTER_API_KEY is not set: add it to .env or pass --no-llm")
    shown = []
    for a in top:
        b = brief.write(a, key, model) if use_llm else brief.template(a)
        shown.append((a, routing.route(a), b))
    checked = sum(b["source"] == model for _, _, b in shown)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(report.render(quarter, len(current), scored, shown, model if use_llm else None))
    tier_a = sum(a.tier == "A" for a in scored)
    print(f"{len(current):,} credit unions, {len(scored)} pass fit, {tier_a} tier A. Report: {args.out}")
    if use_llm:
        print(f"briefs: {checked} of {len(shown)} from the model passed the number check; the rest use the template")

    if args.dry_run:
        return 0
    token = os.getenv("HUBSPOT_TOKEN")
    if not token:
        sys.exit("HUBSPOT_TOKEN is not set: add it to .env or pass --dry-run")
    from .hubspot import HubSpot, company, task
    hs = HubSpot(token)
    print(f"properties created: {hs.ensure_schema()}")
    owners = hs.owner_ids(routing.emails())
    counts = {"created": 0, "updated": 0, "tasks": 0, "tasks skipped (already this quarter)": 0}
    for a, route, b in shown:
        company_id, what, old = hs.upsert(company(a, quarter, route, b))
        counts[what] += 1
        if old.get("cs_task_quarter") == quarter:
            counts["tasks skipped (already this quarter)"] += 1
            continue
        hs.add_task(company_id, task(a, quarter, route, b, owners[route.owner_email]), quarter)
        counts["tasks"] += 1
    print(", ".join(f"{k}: {v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
