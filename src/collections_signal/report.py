"""The one-page report a revenue leader opens from a link. Static HTML, no scripts, no network.

Interaction is HTML and CSS only: rows are <details>, tabs and the territory filter are radio inputs read with
:has(), the method and the counts open with the popover attribute.
"""
from html import escape

from . import signals as s
from .hubspot import task as hubspot_task
from .routing import Route
from .signals import Account

CSS = """
*{box-sizing:border-box}
body{font-family:-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f6f5f1;color:#1d2a2a}
main{max-width:1060px;margin:0 auto;padding:32px 20px 60px}
h1{font-size:26px;margin:0 0 6px;display:flex;gap:10px;align-items:center}
.sub{color:#5b6b6b;margin:0 0 18px;line-height:1.45}
code{background:#ecebe4;padding:1px 4px;border-radius:3px}
button{font:inherit;color:inherit;cursor:pointer}
.q{border:1px solid #1f4e4e;background:#fff;color:#1f4e4e;border-radius:50%;width:26px;height:26px;
  font-size:14px;font-weight:700;flex:none;padding:0}
.q:hover,.q:focus-visible{background:#1f4e4e;color:#fff}
.bar{position:sticky;top:0;z-index:5;display:grid;grid-template-columns:repeat(4,1fr);gap:10px;
  padding:10px 0;background:rgba(246,245,241,.94);backdrop-filter:blur(6px);border-bottom:1px solid #e2e1d9}
.bar button{text-align:left;background:#fff;border:1px solid #dcdcd4;border-radius:8px;padding:10px 14px;
  transition:border-color .15s,box-shadow .15s}
.bar button:hover,.bar button:focus-visible{border-color:#1f4e4e;box-shadow:0 2px 8px rgba(31,78,78,.12)}
.bar b{display:block;font-size:22px}.bar span{font-size:13px;color:#4a5a5a}
.bar i{font-style:normal;font-size:11px;color:#1f4e4e;float:right}
.filter{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:22px 0 12px;font-size:14px}
.filter input{position:absolute;opacity:0;pointer-events:none}
.filter label{border:1px solid #cfcfc6;background:#fff;border-radius:999px;padding:5px 12px;cursor:pointer}
.filter label:hover{border-color:#1f4e4e}
.head,.row>summary{display:grid;grid-template-columns:50px 1fr 120px 150px 130px 20px;gap:10px;align-items:center}
.head{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:#5b6b6b;padding:0 14px 6px}
.row{background:#fff;border:1px solid #dcdcd4;border-radius:8px;margin-bottom:6px;transition:border-color .15s}
.row:hover{border-color:#9fb6b0}.row[open]{border-color:#1f4e4e;box-shadow:0 2px 10px rgba(31,78,78,.1)}
.row>summary{list-style:none;cursor:pointer;padding:11px 14px;font-size:14px}
.row>summary::-webkit-details-marker{display:none}
.row>summary:hover{background:#fafaf6}.row>summary:focus-visible{outline:2px solid #1f4e4e;outline-offset:-2px}
.row>summary::after{content:"▸";color:#1f4e4e;transition:transform .15s}
.row[open]>summary::after{transform:rotate(90deg)}
.row small{color:#5b6b6b}
.num{font-variant-numeric:tabular-nums}
.tc{display:flex;flex-direction:column;align-items:flex-start;gap:2px}.tc small{font-size:11px}
.flat{color:#5b6b6b;font-size:12px}.up{color:#a33b20;font-size:12px}.down{color:#2c6e49;font-size:12px}
.tier{font-weight:700;border-radius:4px;padding:1px 8px;justify-self:start}.A{background:#d6f0a8}.B{background:#f1e4b3}
.chain{border-top:1px solid #ecebe4;padding:12px 14px 16px}
.chain>input{position:absolute;opacity:0;pointer-events:none}
.tabs{display:flex;gap:4px;margin-bottom:12px}
.tabs label{padding:6px 12px;border-radius:6px;cursor:pointer;font-size:13px;color:#4a5a5a;border:1px solid transparent}
.tabs label:hover{background:#f1f0ea}
.tabs label em{font-style:normal;color:#9aa5a5;margin-right:4px}
.chain:has(.k1:checked) .l1,.chain:has(.k2:checked) .l2,.chain:has(.k3:checked) .l3{
  background:#1f4e4e;color:#fff;border-color:#1f4e4e}
.chain:has(.k1:checked) .l1 em,.chain:has(.k2:checked) .l2 em,.chain:has(.k3:checked) .l3 em{color:#b9d3cd}
.chain:has(input:focus-visible) .tabs{outline:2px dashed #9fb6b0;outline-offset:3px;border-radius:6px}
.p{display:none;font-size:14px;line-height:1.5}
.chain:has(.k1:checked) .p1,.chain:has(.k2:checked) .p2,.chain:has(.k3:checked) .p3{display:block}
.p dt{font-weight:700;color:#1f4e4e;margin-top:6px}.p dd{margin:0 0 4px}
.p ol{margin:0;padding-left:20px}.p ol li{margin:3px 0}
.p .rule{color:#5b6b6b;font-size:13px;margin-top:8px}
.task{border:1px solid #dcdcd4;border-radius:8px;overflow:hidden;max-width:640px}
.task header{background:#f1f0ea;padding:10px 14px;border-bottom:1px solid #dcdcd4}
.task header b{display:block}
.task .meta{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}
.task .meta span{font-size:12px;background:#fff;border:1px solid #dcdcd4;border-radius:999px;padding:1px 8px}
.task .body{padding:12px 14px;font-size:13px;color:#304040}
[popover]{max-width:min(520px,92vw);border:1px solid #1f4e4e;border-radius:10px;padding:18px 22px;
  background:#fff;color:#1d2a2a;box-shadow:0 12px 40px rgba(0,0,0,.18);font-size:14px;line-height:1.5}
[popover]::backdrop{background:rgba(29,42,42,.25)}
[popover] h3{margin:0 0 8px;font-size:16px;color:#1f4e4e}
[popover] ul{margin:0;padding-left:18px}[popover] li{margin:4px 0}
.close{float:right;border:0;background:none;font-size:18px;line-height:1;color:#5b6b6b;padding:0 0 0 10px}
.hint{font-size:13px;color:#5b6b6b;margin:0 0 8px}
@media (max-width:760px){
  .bar{grid-template-columns:repeat(2,1fr)}
  .head{display:none}
  .row>summary{grid-template-columns:36px 1fr 20px}
  .row>summary>.c3,.row>summary>.c4,.row>summary>.c5{display:none}
}
"""

TABS = (("k1", "l1", "Brief"), ("k2", "l2", "Why it scored"), ("k3", "l3", "HubSpot task"))


def _popover(pid: str, title: str, body: str) -> str:
    return (f'<div id="{pid}" popover><button class="close" popovertarget="{pid}" popovertargetaction="hide" '
            f'aria-label="Close">×</button><h3>{title}</h3>{body}</div>')


def _trend(a: Account) -> str:
    if a.change_pp is None:
        return ""
    pp = round(a.change_pp, 2) + 0.0  # + 0.0 turns -0.0 into 0.0, so a flat year never reads "-0.00"
    if pp == 0:
        return ' <span class="flat">flat</span>'
    cls, arrow = ("up", "▲") if pp > 0 else ("down", "▼")
    return f' <span class="{cls}">{arrow} {pp:+.2f} pts</span>'


def _task_panel(a: Account, quarter: str, route: Route, brief: dict) -> str:
    owner = f"{route.territory} rep" if route.action == "rep task" else "reviewer"
    t = hubspot_task(a, quarter, route, brief, owner)["properties"]
    # hs_task_body is escaped by hubspot.task (HubSpot renders it as rich text), so it goes in as is.
    return (f'<div class="task"><header><b>{escape(t["hs_task_subject"])}</b>'
            f'<div class="meta"><span>{escape(t["hs_task_type"].title())}</span>'
            f'<span>{escape(t["hs_task_priority"].title())} priority</span>'
            f'<span>Owner: {escape(owner)}</span>'
            f'<span>On company: NCUA charter {escape(a.charter)}</span></div></header>'
            f'<div class="body">{t["hs_task_body"]}</div></div>'
            f'<p class="rule">Created by the run, one per account per quarter. The rep calls; the brief is a start, '
            f'not a script.</p>')


def _row(i: int, t: int, a: Account, route: Route, brief: dict, quarter: str) -> str:
    reasons = "".join(f"<li>{escape(r)}</li>" for r in a.reasons)
    tabs = "".join(f'<label class="{lc}" for="r{i}{k}"><em>{n + 1}</em>{name}</label>'
                   for n, (k, lc, name) in enumerate(TABS))
    radios = "".join(f'<input type="radio" class="{k}" name="tab-{i}" id="r{i}{k}"{" checked" if k == "k1" else ""}>'
                     for k, _, _ in TABS)
    who = "rep" if route.action == "rep task" else "review"
    return (
        f'<details class="row" data-t="{t}"><summary>'
        f'<span class="tc"><span class="tier {a.tier}">{a.tier}</span><small>{a.points} pts</small></span>'
        f'<span><b>{escape(a.name.title())}</b><br><small>{escape(a.city.title())}, {escape(a.state)} · '
        f'{a.members:,} members</small></span>'
        f'<span class="c3 num">{a.delinquent_loans:,}</span>'
        f'<span class="c4 num">{a.delinquency * 100:.2f}%{_trend(a)}</span>'
        f'<span class="c5">{escape(route.territory)} {who}</span></summary>'
        f'<div class="chain">{radios}<div class="tabs" role="presentation">{tabs}</div>'
        f'<div class="p p1"><dl><dt>Why now</dt><dd>{escape(brief["why_now"])}</dd>'
        f'<dt>Opener</dt><dd>{escape(brief["opener"])}</dd><dt>Ask</dt><dd>{escape(brief["question"])}</dd></dl>'
        f'<p class="rule">Written from the filing\'s facts only. Code rejects a brief with any number not in them.</p></div>'
        f'<div class="p p2"><ol>{reasons}</ol><p class="rule">{a.points} of 4 timing points; {s.TIER_A}+ makes tier A. '
        f'Also {a.early_share * 100:.2f}% of loans are one to two months late.</p></div>'
        f'<div class="p p3">{_task_panel(a, quarter, route, brief)}</div>'
        f'</div></details>'
    )


def _filter(shown: list[tuple[Account, Route, dict]]) -> tuple[str, str, dict[str, int]]:
    """Territory radios, the CSS that hides other rows, and territory -> index. Ids come from the index only."""
    counts: dict[str, int] = {}
    for _, route, _ in shown:
        counts[route.territory] = counts.get(route.territory, 0) + 1
    order = sorted(counts, key=lambda k: (-counts[k], k))
    index = {name: n for n, name in enumerate(order)}
    on = "background:#1f4e4e;color:#fff;border-color:#1f4e4e"
    css = [f"main:has(#t-all:checked) label[for=t-all]{{{on}}}"]
    html = [f'<span>Territory:</span><input type="radio" name="terr" id="t-all" checked>'
            f'<label for="t-all">All ({len(shown)})</label>']
    for name in order:
        n = index[name]
        html.append(f'<input type="radio" name="terr" id="t{n}"><label for="t{n}">{escape(name)} ({counts[name]})</label>')
        css.append(f'main:has(#t{n}:checked) .row:not([data-t="{n}"]){{display:none}}'
                   f"main:has(#t{n}:checked) label[for=t{n}]{{{on}}}")
    return "".join(html), "".join(css), index


def render(quarter: str, total: int, scored: list[Account], shown: list[tuple[Account, Route, dict]],
           model: str | None) -> str:
    tier_a = sum(a.tier == "A" for a in scored)
    tier_b = len(scored) - tier_a
    filter_html, filter_css, index = _filter(shown)
    rows = "".join(_row(i, index[route.territory], a, route, b, quarter) for i, (a, route, b) in enumerate(shown))
    briefs = f"written by <code>{escape(model)}</code> and checked by code" if model else "template briefs (no model)"
    timing = (f"<li>Delinquency up {s.RISING_PP:.2f}+ pts on a year earlier</li>"
              f"<li>{s.EARLY_SHARE * 100:.1f}%+ of loans one to two months late</li>"
              f"<li>Net charge-offs {s.CHARGE_OFF_RATE * 100:.2f}%+ annualized</li>"
              f"<li>{s.HIGH_VOLUME:,}+ loans two months or more late</li>")
    pops = "".join([
        _popover("p-filed", f"{total:,} credit unions filed",
                 f"<p>Every federally insured credit union in the NCUA call report for the quarter ending {quarter}, "
                 "compared with the same quarter a year earlier. Each is matched by charter number, the key HubSpot "
                 "finds the company by on every rerun.</p>"),
        _popover("p-fit", f"{len(scored):,} pass fit",
                 f"<p>{s.MIN_MEMBERS:,}+ members and {s.MIN_DELINQUENT_LOANS}+ loans two months or more late. At that "
                 "size collections calls are a team's daily work, which is where a voice agent pays off.</p>"),
        _popover("p-a", f"{tier_a} tier A",
                 f"<p>{s.TIER_A}+ of these four timing points, one each:</p><ul>{timing}</ul>"
                 "<p>Each gets a call task for the territory rep in HubSpot, with the brief. Contact enrichment would "
                 f"run here only: {tier_a} accounts, not {total:,}. This page shows the top {len(shown)}.</p>"),
        _popover("p-b", f"{tier_b} tier B",
                 "<p>One or two timing points. A review task goes to one person, who decides whether a rep should "
                 "spend time on it. No enrichment spend until they say yes.</p>"),
        _popover("how", "How an account gets here",
                 "<ul><li><b>Signal.</b> The quarterly call report: loans two or more months late (count and amount), "
                 "loans one to two months late, charge-offs and recoveries, members. Compared with a year earlier.</li>"
                 "<li><b>Account.</b> Matched by NCUA charter number, the key a HubSpot company is found by.</li>"
                 f"<li><b>Fit.</b> {s.MIN_MEMBERS:,}+ members and {s.MIN_DELINQUENT_LOANS}+ loans two months late.</li>"
                 f"<li><b>Timing.</b> One point each:<ul>{timing}</ul></li>"
                 f"<li><b>Route.</b> {s.TIER_A}+ points: a call task for the territory owner in HubSpot. 1–2 points: "
                 "a review task, and a person decides. Territories by state, owners in <code>routing.json</code>.</li>"
                 "<li><b>Brief.</b> The model writes three lines from the facts; code rejects any brief with a number "
                 "that isn't in them. Scores, tiers and routing stay in code.</li></ul>"),
    ])
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Collections signal · {quarter}</title>
<style>{CSS}{filter_css}</style></head><body><main>
<h1>Which US credit unions need collections help this quarter
<button class="q" popovertarget="how" aria-label="How an account gets here">?</button></h1>
<p class="sub">Built from the public NCUA call report for the quarter ending {quarter}, every federally insured credit union.
Signal, account, score, route: the rules are in code, the brief is {briefs}.</p>
<div class="bar">
<button popovertarget="p-filed"><i>how?</i><b>{total:,}</b><span>credit unions filed</span></button>
<button popovertarget="p-fit"><i>how?</i><b>{len(scored):,}</b><span>pass fit</span></button>
<button popovertarget="p-a"><i>how?</i><b>{tier_a}</b><span>tier A: call task to the rep</span></button>
<button popovertarget="p-b"><i>how?</i><b>{tier_b}</b><span>tier B: a person reviews first</span></button>
</div>
<div class="filter">{filter_html}</div>
<p class="hint">Top {len(shown)} accounts. Open one to see the brief, why it scored, and the task the rep gets in HubSpot.</p>
<div class="head"><span>Tier</span><span>Credit union</span><span>Loans 2+ mo late</span><span>Delinquency, YoY</span>
<span>Routed to</span><span></span></div>
{rows}
<p class="sub" style="margin-top:28px">What this can't see: the call report has no data on call centers, vendors or how a credit
union collects today. Those are the first questions on the call.</p>
{pops}
</main></body></html>"""
