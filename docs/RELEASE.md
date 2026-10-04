# Geotech Lab — release checklist (engineering-controls D2/R3)

Copy this block per release into `docs/QA_<date>.md` and tick each line **with evidence** (command output, counts, a link), not an assertion.

- [ ] Commit being released: ______ ; commit the target site actually runs after deploy: ______ (`/api/method/frappe.utils.change_log.get_versions`)
- [ ] Static gate: `ruff check` (CI flags) · `python3 ~/.claude/bin/portfolio_check.py <app> --ratchet` exit 0 · `bench build --app` if `public/` changed
- [ ] Fresh site installed WITHOUT migrating vs migrated: row counts compared (B155)
- [ ] Full suite on the fresh site: ____ tests, 0 failed, 0 skipped, exit code checked
- [ ] Migrated a restored copy of the longest-lived site ((bench CLAUDE.md)-class): clean (R2)
- [ ] Patches added for every rule/status/fieldtype change; each patch run twice, state identical (R1)
- [ ] docs/FLOWS.md: flows walked ___ of ___ as single-role non-Administrator + System Manager; every exclusion printed with reason
- [ ] Performance: slowest list view / report timed on realistic volume ____ ms; EXPLAIN read (R4)
- [ ] Seed/reference-data parity with cloud checked (blind spot 3)
- [ ] Backup taken before deploy: ______ ; restore proven: ______ ; rollback = ______ (R3)
- [ ] Regulator/sandbox walk after any change that alters a filing (if applicable)
- [ ] Ledger: new rows added, CLAIMED-DONE rows listed for Kamran; nothing closed by me
- [ ] Not tested, and why: ______
