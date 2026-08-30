# Advisory — Books Research, 27 Aug 2026

**Source:** portfolio Books Research programme (Khorikov *Unit Testing*, Nygard *Release It!*,
Humble & Farley *Continuous Delivery*, Kimball *Data Warehouse Toolkit*).
Method is governed by `books-research-doctrine` in the portfolio memory: a book is a
HYPOTHESIS, never a citation — every item below resolves to a `file:line` in THIS repo.

**Status of the changes described here:** written and verified in the working tree,
**uncommitted**. Nothing was pushed or deployed. Review `git diff`, decide, commit under
your own authorship, then record the outcome in this project's memory.

**Ownership:** this project owns the decision. Where an item says DECISION NEEDED, no
change was made.

---

**Project:** `lab_management`

| Ref | Status | Finding |
|---|---|---|
| BKF-2 | DONE — review | No CI |


## BKF-2 — No CI

**Status:** DONE — review

New `.github/workflows/ci.yml`: lint, outbound-timeout gate, and real server tests
(MariaDB + Redis + fresh site with erpnext). All 18 test files here are `FrappeTestCase`, so a
site is required — a "pip install frappe" job would run nothing and pass. Lint non-blocking
initially.


---

## What to do with this file

1. Review the working-tree diff for each item.
2. Accept, amend or discard — **your call**.
3. Commit under this project's own authorship.
4. Record the outcome in this project's memory, then delete this advisory.

## Re-running the checks

The scanners live in `/home/mkb_cma/my-bench/books_research/scans/` and re-run standalone:

```bash
python3 /home/mkb_cma/my-bench/books_research/scans/scan_release_it.py            # outbound timeouts
python3 /home/mkb_cma/my-bench/books_research/scans/scan_declared_dependencies.py # hooks vs pyproject
python3 /home/mkb_cma/my-bench/books_research/scans/scan_false_confidence_tests.py# tests that cannot fail
python3 /home/mkb_cma/my-bench/books_research/scans/scan_ledger_archived_filter.py# ZikEco only
```
