# ADVISORY — the sidebar is a running order, not a pile

**Raised from ZikEco, 24 September 2026. No code in this repository has been changed.**

Kamran, looking at ZikEco's GHG Core menu: *"is the sequence of the side bar forms aligned with
a user's journey? they should be for improved UI and UX."*

It was not. `GHG Activity Log` sat first and `GHG Facility` ninth — and Activity Log has a
**mandatory** Link to Facility. The first form a new consultant opened could not be filled until
the ninth one existed. Two more of the same kind turned up: forms the engine writes sat above
the inputs that produce them, and two Canadian forms were filed inside a section headed
"Reports".

**The cause is the part that matters to you.** Nothing had ever asserted the order. The module
completion standard checks that every form is *reachable* and has exactly one entry — never
*where* that entry sits. So for months every new form was appended to the end of its section.

## What a scan of this repository found

One: `Test Worksheet` (#4) requires `Test Method` (#5) via `test_method`.

A single position, and the two are adjacent, so the fix is to swap them.



## What ZikEco did, if you want to copy it

1. Ordered each menu as a journey, in named sections rather than one flat "Forms" pile —
   `1. Set up → 2. Record activity → 3. Results → 4. Evidence and disclosure`.
2. Where an external standard settles the order, used the standard instead of taste: Scope 3
   follows the GHG Protocol's categories 1–15; Process Safety follows 29 CFR 1910.119, which
   runs (d) process safety information before (e) process hazard analysis.
3. Added `zikeco/tests/test_sidebar_follows_the_journey.py`, which asserts the parts that are
   not a judgement, and which reads a Frappe **Workspace**'s `links` as readily as a V3
   sidebar's `items`:
   * a form never precedes a form it has a **mandatory Link** to, within the same menu;
   * a DocType is never filed under a heading called "Reports";
   * no item sits before the first section or card break;
   * where a file carries `idx`, it matches file order — a stale `idx` reorders the rendered
     menu while the file still reads correctly.
4. Reordered with a helper that **refuses to lose anything**: it takes the journey as a list of
   targets and fails if it names something absent or leaves something out. It caught two typos
   immediately instead of silently dropping those links.

Mutation-checked: restoring the shipped order fails three of the tests.

## Suggested next step

Run the scan against this repo, decide which of the inversions above are real and which are
shared masters you are happy to leave in a setup card, then copy the test in so the order cannot
drift again. Grouping stays a judgement and belongs in the JSON; the test only holds the rules
that are decidable.
