# Geotech Lab — Claude Code context

Portfolio rules: `~/.claude/CLAUDE.md` (loaded automatically). This file is what is specific to Geotech Lab.

<!-- zikpro:session-protocol v1 — managed block; canonical text in ~/.claude/templates/session_protocol.md, keep copies identical -->
## Session protocol — do this yourself, every session, without being asked

**Product:** Geotech Lab · **Tier:** GPL-3 · **Repo:** Zikpro/lab_management · main · **Site:** see bench CLAUDE.md · **Gate:** `bench run-tests --app lab_management --test-category all`

**1. At the very start, before the user's task — run:**
`/home/mkb_cma/.claude/bin/inbox.sh /home/mkb_cma/my-bench/apps/lab_management`
It lists pending `ADVISORY-*.md` files, unswept broadcasts, Books Research scanner hits for
this product, and the state of `docs/TASK_LEDGER.md`. Act on all of it per
`~/.claude/CLAUDE.md` §0 (verify advisories against code; sweep broadcasts and log them in
`BROADCASTS_SWEPT.md`; judge scanner hits as hypotheses).

**2. Read `docs/TASK_LEDGER.md` in full.** It is the product's append-only task list. A task
stays until **Kamran** says close it, however old. If it says "NOT YET MIGRATED", first migrate
every open item from the source registers it lists (read them by absolute path) into the table.

**3. Your first reply states, in this order:** what this product is for (2 lines) · the
oldest 5 OPEN ledger items with ages · anything CLAIMED-DONE awaiting Kamran · pending
advisories / unswept broadcasts / scanner hits · then your plan for the user's task.

**4. While working:** follow `~/.claude/CLAUDE.md` §0 loop and the rules in `~/.claude/rules/` (testing journey in `testing.md`, controls in `engineering-controls.md`; read any that did not auto-load). Any task
raised in conversation (by Kamran, a client, a review, a scanner, a test failure you cannot fix
now) gets a ledger row the same session. Maintain `docs/FLOWS.md` (every user journey: role →
goal → steps → expected result); a flow without a walk is a gap.

**5. Before you stop:** run `python3 /home/mkb_cma/.claude/bin/portfolio_check.py /home/mkb_cma/my-bench/apps/lab_management --ratchet` (must exit 0; a rising count is a regression), then update `docs/TASK_LEDGER.md` (new rows; `CLAIMED-DONE <evidence>
<date>` where you believe something fixed — never CLOSED), `BROADCASTS_SWEPT.md`, and a
`docs/QA_<date>.md` exit report if anything was built. Commit these with the code (stage
named files). Do not push, deploy or touch a live site unless Kamran asked.
<!-- /zikpro:session-protocol -->

## Product notes

_Add: architecture decisions that are locked, recurring defects, how to seed/test. Keep incident write-ups in docs/, not here._
