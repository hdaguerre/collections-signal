# Interactive report page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn `site/index.html` into a no-script interactive page: pinned counts with popovers, compact rows that open to a Brief / Why it scored / HubSpot task chain view, a "?" method popover, a territory filter.

**Architecture:** All in `report.render` (same signature). Rows become `<details>`; tabs and the territory filter are radio inputs styled with `:has()`; popovers use the HTML `popover` attribute. The HubSpot tab calls `hubspot.task()` so the preview is the real payload.

**Tech Stack:** Python 3, stdlib `html.escape`, plain HTML/CSS. Cloudflare Workers static assets.

**Spec:** `docs/superpowers/specs/2026-12-29-interactive-report-design.md`

## Global Constraints
- No `<script`, no external URLs (fonts, CDNs) in the output.
- Every string from the filing or the model goes through `escape()`; `hs_task_body` is already escaped by `hubspot.task`.
- No owner emails on the page; owner shown as "<territory> rep" or "reviewer".
- `report.render(quarter, total, scored, shown, model)` signature unchanged (`__main__.py` untouched).

## Review Focus
- Account name with HTML characters → escaped in the summary row and the task subject (test).
- Territory filter: ids built from an index, never from the territory string (test checks filter labels and counts).
- Two rows open at once: each row's tabs use their own radio group name (test: distinct `name="tab-<i>"`).
- Owner email never rendered (test).
- Account with `change_pp is None` → no trend arrow, no crash (test).

---

### Task 1: Interactive `report.render`

**Files:**
- Modify: `src/collections_signal/report.py`
- Test: `tests/test_collections_signal.py`

**Interfaces:**
- Consumes: `hubspot.task(a, quarter, route, brief, owner_id) -> {"properties": {...}}`
- Produces: `report.render(...) -> str` (unchanged signature)

- [ ] **Step 1: Write `test_report_is_interactive_without_script`**: two accounts (South and West, second one named `"<x> cu"` with `change_pp=None`), asserts: no `<script`, no `http`, `html.count("<details") == 2`, `popovertarget="how"` present, `name="tab-0"` and `name="tab-1"` present, `"South (1)"` and `"West (1)"` present, `"&lt;X&gt;"` present and `"<X>"` absent, `"Collections signal: call"` present, `"south@x.com"` absent.
- [ ] **Step 2: Run** `PYTHONPATH=src .venv/bin/python -m pytest -q`, expect the new test to FAIL.
- [ ] **Step 3: Rewrite `report.py`**: sticky `.bar` with four count buttons each opening its own popover; title with `?` opening `#how` (old footer content); territory radios (`#t-all`, `#t0..`) + per-territory CSS rule hiding other rows; `<details class="row" data-t="<i>">` with grid summary and three radio tabs (`Brief`, `Why it scored`, `HubSpot task`).
- [ ] **Step 4: Run tests**, expect 9 pass.
- [ ] **Step 5: Commit** `report: interactive page, no script (chain view with HubSpot task preview, territory filter, popovers)`.

### Task 2: Regenerate, check, ship

- [ ] **Step 1:** `PYTHONPATH=src .venv/bin/python -m collections_signal --dry-run` (model briefs); expect 25 of 25 pass the number check.
- [ ] **Step 2:** Headless Chrome screenshot `docs/report.png` (`--headless=new --screenshot --window-size=1200,1500`); look at it. Check in a browser: a row opened on the HubSpot tab, filter set to one territory, `?` popover open.
- [ ] **Step 3:** `security-review` on the diff.
- [ ] **Step 4:** `npx wrangler deploy`; load the live URL.
- [ ] **Step 5:** Commit site + screenshot, push.
