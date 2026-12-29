import json

import pandas as pd
import pytest

from collections_signal import brief, report, signals
from collections_signal.hubspot import company, task
from collections_signal.routing import Routing

CONFIG = {"territories": {"West": ["CA", "WA"], "South": ["TX"]},
          "owners": {"West": "west@x.com", "South": "south@x.com"}, "reviewer": "review@x.com"}


def frame(**over):
    row = {"charter": "1", "name": "TEST CU", "city": "AUSTIN", "state": "TX", "assets": 2e9, "loans": 1e9,
           "delinquent_amount": 12e6, "early_amount": 11e6, "members": 120_000, "charged_off_ytd": 7e6,
           "recovered_ytd": 1e6, "delinquent_loans": 1_500}
    row.update(over)
    return pd.DataFrame([row])


def scored(cur=None, prior=None):
    cur = frame() if cur is None else cur
    prior = frame(delinquent_amount=10e6) if prior is None else prior
    return signals.accounts(signals.table(cur, prior, 9))


def test_all_four_points_make_tier_a():
    [a] = scored()
    assert a.tier == "A" and a.points == 4
    assert a.reasons[0] == "delinquency up 0.20 pts on a year earlier"
    assert a.charge_off_rate == pytest.approx(6e6 / 1e9 * 12 / 9)


def test_small_credit_unions_fail_fit():
    assert scored(frame(members=49_999)) == []
    assert scored(frame(delinquent_loans=249)) == []


def test_one_point_is_review_tier():
    cur = frame(charged_off_ytd=1e6, delinquent_loans=300)  # only the early-stage share scores
    [a] = scored(cur, frame(delinquent_amount=12e6))
    assert (a.tier, a.points) == ("B", 1)


def test_no_points_is_dropped_and_no_prior_year_is_not_rising():
    cur = frame(early_amount=1e6, charged_off_ytd=1e6, delinquent_loans=300)
    assert scored(cur, frame(delinquent_amount=12e6)) == []
    [a] = scored(frame(), frame(charter="other"))
    assert a.change_pp is None and a.points == 3


def test_numbers_check():
    [a] = scored()
    f = signals.facts(a)
    assert brief.numbers_ok({"why_now": "1,500 late loans and 1.20% delinquency", "opener": "", "question": ""}, f)
    assert not brief.numbers_ok({"why_now": "delinquency doubled to 2.4%", "opener": "", "question": ""}, f)


class FakeSession:
    def __init__(self, contents):
        self.contents = list(contents)

    def post(self, url, **kw):
        content = self.contents.pop(0)
        r = type("R", (), {})()
        r.status_code = 200
        r.json = lambda: {"choices": [{"message": {"content": content}}]}
        r.raise_for_status = lambda: None
        return r


def test_model_brief_with_a_made_up_number_falls_back_to_template():
    [a] = scored()
    bad = json.dumps({"why_now": "Up 40% this year.", "opener": "x", "question": "y"})
    b = brief.write(a, "k", "m", FakeSession([bad, bad]))
    assert b["source"].startswith("template") and "TEST CU" in b["why_now"]
    good = json.dumps({"why_now": "1,500 loans are two months late.", "opener": "x", "question": "y"})
    assert brief.write(a, "k", "m", FakeSession([good]))["source"] == "m"
    tagged = json.dumps({"why_now": "<img src=x onerror=alert(1)>", "opener": "x", "question": "y"})
    link = json.dumps({"why_now": "See https://evil.example", "opener": "x", "question": "y"})
    assert brief.write(a, "k", "m", FakeSession([tagged, link]))["source"].startswith("template")


def test_routing():
    r = Routing(CONFIG)
    [a] = scored()
    assert (r.route(a).action, r.route(a).owner_email) == ("rep task", "south@x.com")
    [far] = scored(frame(state="ZZ"))
    assert r.route(far).action == "review"
    with pytest.raises(ValueError):
        Routing({**CONFIG, "territories": {"West": ["TX"], "South": ["TX"]}})


def test_hubspot_payloads_and_report():
    [a] = scored()
    route = Routing(CONFIG).route(a)
    b = brief.template(a)
    p = company(a, "2026-09", route, b)["properties"]
    assert p["ncua_charter_number"] == "1" and p["cs_tier"] == "A" and p["cs_delinquency_change_pts"] == 0.2
    t = task(a, "2026-09", route, b, "42")["properties"]
    assert t["hubspot_owner_id"] == "42" and t["hs_task_type"] == "CALL"
    evil = brief.template(a) | {"opener": "<b>hi</b>"}
    assert "&lt;b&gt;" in task(a, "2026-09", route, evil, "42")["properties"]["hs_task_body"]
    html = report.render("2026-09", 10, [a], [(a, route, b)], None)
    assert "Test Cu" in html and "<script" not in html


def test_report_is_interactive_without_script():
    from dataclasses import replace
    [a] = scored()
    west = replace(a, name="<x> cu", state="CA", delinquency_prior=None)
    r = Routing(CONFIG)
    shown = [(x, r.route(x), brief.template(x)) for x in (a, west)]
    html = report.render("2026-09", 10, [a, west], shown, None)
    assert "<script" not in html and "http" not in html
    assert html.count("<details") == 2 and 'popovertarget="how"' in html
    assert 'name="tab-0"' in html and 'name="tab-1"' in html
    assert "South (1)" in html and "West (1)" in html
    assert "&lt;X&gt;" in html and "<X>" not in html
    assert "Collections signal: call" in html and "south@x.com" not in html


def test_report_flat_trend_never_reads_minus_zero():
    from dataclasses import replace
    [a] = scored()
    flat = replace(a, delinquency_prior=a.delinquency + 0.000001)
    html = report.render("2026-09", 10, [flat], [(flat, Routing(CONFIG).route(flat), brief.template(flat))], None)
    assert "-0.00" not in html and ">flat<" in html and "4 pts" in html


def test_change_matches_the_rates_as_shown():
    from dataclasses import replace
    [a] = scored()
    tiny = replace(a, delinquency=0.011249, delinquency_prior=0.011251)  # shown 1.12% vs 1.13%
    f = signals.facts(tiny)
    assert (f["delinquency_rate"], f["delinquency_rate_a_year_earlier"], f["change_in_points"]) == ("1.12%", "1.13%", "-0.01")
    same = replace(a, delinquency=0.0112, delinquency_prior=0.011201)
    assert signals.facts(same)["change_in_points"] == "0.00"
    html = report.render("2026-09", 10, [tiny], [(tiny, Routing(CONFIG).route(tiny), brief.template(tiny))], None)
    assert "-0.01 pts" in html and "-0.00" not in html


def test_filter_and_column_heads_sit_in_the_pinned_bar():
    [a] = scored()
    html = report.render("2026-09", 10, [a], [(a, Routing(CONFIG).route(a), brief.template(a))], None)
    assert ".top{position:sticky" in html and ".bar{position:sticky" not in html
    top, filt, head, end, row = (html.index('<div class="top">'), html.index('<div class="filter">'),
                                 html.index('<div class="head">'), html.index("</div></div>\n<details"), html.index("<details"))
    assert top < filt < head < end < row


def test_blind_spots_live_in_the_method_popover():
    [a] = scored()
    html = report.render("2026-09", 10, [a], [(a, Routing(CONFIG).route(a), brief.template(a))], None)
    assert html.count("call centers, vendors") == 1 and "margin-top:28px" not in html
    assert html.index('id="how"') < html.index("What it can") < html.index("</div>", html.index('id="how"'))
