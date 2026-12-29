# Interactive report page: design

## Intent
The report is for Frank (hiring manager, CRO). A static table invites a skim and a close. Every click should show
him one more link of the JD's chain (signal → qualify → route → AI prep → person steps in), ending at what lands on
his rep's desk: the HubSpot task.

## Goals
- Counts pinned in a bar while scrolling.
- Compact rows that open to a chain view with three tabs: **Brief**, **Why it scored**, **HubSpot task**.
- "?" next to the title opens the method (today's footer). Each count in the bar opens its own short popover on how
  that number is reached.
- Territory filter: All / South / Midwest / West / Northeast.

## Non-goals
- No tier filter (all 25 shown rows are tier A), no sort, no extra rows, no new model calls.

## Anti-goals
- No `<script>`: the `"<script" not in html` test and the "no scripts" docstring stay true.
- No third-party fonts, CDNs or network calls. No owner emails on the page.
- No new numbers: everything shown still comes from the filing or from code that already exists.

## Approaches
- **A. Polish + basic interaction:** pinned counts, rows that open to show the brief and reasons, "?" popover, territory filter.
- **B. A + chain view in each row (picked):** the opened row has tabs, and the HubSpot task tab shows the exact task the rep
  gets. Picked because it shows Frank his own process end to end.
- Ruled out: inline JS for sort/filter (Hernan: no script).

## Decided
- Plain HTML/CSS only: `<details>` for rows, `popover` attribute for "?" and count popovers, radio inputs with
  `:has()` for the territory filter and the per-row tabs.
- HubSpot task tab is built by calling `hubspot.task()` with owner placeholder text, so the preview matches the real
  payload. Its body is already escaped by `hubspot.task`; the subject gets escaped in `report.py`. Shows subject,
  type, priority, owner as "<territory> rep" (or "reviewer"), body.

## Sketch
```
[ 4,271 filed ? ] [ 306 pass fit ? ] [ 72 tier A ? ] [ 234 tier B ? ]   ← pinned
Which US credit unions need collections help this quarter (?)
Territory: (All) (South 13) (Midwest 6) (West 5) (Northeast 1)
▸ A  Mountain America · Sandy, UT    22,623 late   1.52% ▲0.22   West rep
▾ A  America First · Riverdale, UT   13,781 late   1.49% ▲0.20   West rep
     [Brief] [Why it scored] [HubSpot task]
     Subject: Collections signal: call America First   CALL · HIGH · owner: West rep
     Tier A, 4 point(s), 2026-09 call report. - delinquency up 0.20 pts ...
```

## Left to the builder
Exact colors, spacing, and how the tier badge and trend arrows look; keep the current teal/cream palette. Old
browsers without `:has()`/`popover`: the table still reads, filter and popovers do nothing.

## Done when
Tests pass (updated for the new markup), rerun with model briefs, deploy, `docs/report.png` re-shot, a screenshot
check of a row opened on the HubSpot tab and the filter set to one territory, `security-review` before push.
