"""The one-page report a revenue leader opens from a link. Static HTML, no scripts, no network."""
from html import escape

from . import signals as s
from .routing import Route
from .signals import Account

CSS = """
body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f6f5f1;color:#1d2a2a}
main{max-width:1060px;margin:0 auto;padding:32px 20px 60px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:18px;margin:34px 0 10px}
.sub{color:#5b6b6b;margin:0 0 22px}
.funnel{display:flex;gap:10px;flex-wrap:wrap}
.step{background:#fff;border:1px solid #dcdcd4;border-radius:8px;padding:12px 16px;min-width:150px}
.step b{display:block;font-size:24px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #dcdcd4;font-size:14px}
th,td{padding:9px 10px;border-bottom:1px solid #ecebe4;text-align:left;vertical-align:top}
th{background:#1f4e4e;color:#fff;font-weight:600}
.tier{font-weight:700;border-radius:4px;padding:1px 7px}.A{background:#d6f0a8}.B{background:#f1e4b3}
.brief{color:#304040;font-size:13px;margin-top:6px}.brief b{color:#1f4e4e}
ul{margin:4px 0 0 18px;padding:0}code{background:#ecebe4;padding:1px 4px;border-radius:3px}
.note{background:#fff;border-left:4px solid #1f4e4e;padding:12px 16px}
"""


def _row(a: Account, route: Route, brief: dict) -> str:
    change = "" if a.change_pp is None else f"<br><small>{a.change_pp:+.2f} pts YoY</small>"
    reasons = "".join(f"<li>{escape(r)}</li>" for r in a.reasons)
    return (
        f"<tr><td><span class='tier {a.tier}'>{a.tier}</span></td>"
        f"<td><b>{escape(a.name.title())}</b><br><small>{escape(a.city.title())}, {escape(a.state)} · "
        f"{a.members:,} members</small>"
        f"<div class='brief'><b>Why now:</b> {escape(brief['why_now'])}<br><b>Opener:</b> {escape(brief['opener'])}"
        f"<br><b>Ask:</b> {escape(brief['question'])}</div></td>"
        f"<td>{a.delinquent_loans:,}</td><td>{a.delinquency * 100:.2f}%{change}</td>"
        f"<td>{a.early_share * 100:.2f}%</td><td><ul>{reasons}</ul></td>"
        f"<td>{escape(route.action)}<br><small>{escape(route.territory)}</small></td></tr>"
    )


def render(quarter: str, total: int, scored: list[Account], shown: list[tuple[Account, Route, dict]],
           model: str | None) -> str:
    tier_a = sum(a.tier == "A" for a in scored)
    tier_b = len(scored) - tier_a
    rows = "".join(_row(*x) for x in shown)
    briefs = f"written by <code>{escape(model)}</code> and checked by code" if model else "template briefs (no model)"
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Collections signal · {quarter}</title>
<style>{CSS}</style></head><body><main>
<h1>Which US credit unions need collections help this quarter</h1>
<p class="sub">Built from the public NCUA call report for the quarter ending {quarter}, every federally insured credit union.
Signal, account, score, route: the rules are in code, the brief is {briefs}.</p>
<div class="funnel">
<div class="step"><b>{total:,}</b>credit unions filed</div>
<div class="step"><b>{len(scored):,}</b>pass fit ({s.MIN_MEMBERS:,}+ members, {s.MIN_DELINQUENT_LOANS}+ late loans)</div>
<div class="step"><b>{tier_a}</b>tier A: task to the territory rep</div>
<div class="step"><b>{tier_b}</b>tier B: a person reviews first</div>
</div>
<h2>Top {len(shown)} accounts</h2>
<table><tr><th>Tier</th><th>Credit union and brief</th><th>Loans 2+ months late</th><th>Delinquency</th>
<th>1–2 months late</th><th>Why it scored</th><th>Routed to</th></tr>{rows}</table>
<h2>How an account gets here</h2>
<div class="note"><ul>
<li><b>Signal.</b> The quarterly call report: loans two or more months late (count and amount), loans one to two months
late, charge-offs and recoveries, members. Compared with the same quarter a year earlier.</li>
<li><b>Account.</b> Matched by NCUA charter number, the key a HubSpot company is found by on every rerun.</li>
<li><b>Fit.</b> {s.MIN_MEMBERS:,}+ members and {s.MIN_DELINQUENT_LOANS}+ loans two months late: collections calls are a team's daily work.</li>
<li><b>Timing, one point each.</b> Delinquency up {s.RISING_PP:.2f}+ pts on a year earlier; {s.EARLY_SHARE * 100:.1f}%+ of loans one
to two months late; net charge-offs {s.CHARGE_OFF_RATE * 100:.2f}%+ annualized; {s.HIGH_VOLUME:,}+ loans two months late.</li>
<li><b>Route.</b> {s.TIER_A}+ points: a call task for the territory owner in HubSpot. 1–2 points: a review task, and a person
decides. Territories by state, owners in <code>routing.json</code>.</li>
<li><b>Brief.</b> The model writes three lines from the facts; code rejects any brief with a number that isn't in them.</li>
<li><b>Enrichment spend.</b> Contacts (Clay or similar) would run on tier A only: {tier_a} accounts, not {total:,}.</li>
</ul></div>
<p class="sub" style="margin-top:28px">What this can't see: the call report has no data on call centers, vendors or how a credit
union collects today. Those are the first questions on the call.</p>
</main></body></html>"""
