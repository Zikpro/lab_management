# Geotech Lab — task ledger (append-only)

**Rule (Kamran, 4 Oct 2026):** once a task is in a register it does not vanish however old
it is, until Kamran says close it. A newer dated register does NOT supersede an older one:
every open item in the sources below carries forward into this ledger.

**Status values:** `OPEN` · `CLAIMED-DONE <commit/evidence> <date>` (awaiting Kamran's
word — stays listed) · `CLOSED by Kamran <date> "<his words>"` (only he sets this).
Never delete a row, never reword an item away, never mark CLOSED yourself.

## Items — table rows only: `| ID | opened | source | item | OPEN |`

| ID | opened | source | item | status |
|---|---|---|---|---|
| ENG-1 | 2026-10-04 | CTO review, Kamran agreed | portfolio_check baseline recorded 4 Oct (docs/portfolio_check_baseline.json): burn each hit class down to 0 by judging every hit (fix now, withdraw with reason, or sub-row). Ratchet: counts must never rise | OPEN |
| ENG-2 | 2026-10-04 | CTO review, Kamran agreed | S1 tenant-isolation test as a single-role non-Admin across REST, search_link, reports, dashboards, print (engineering-controls S1) — N/A only if the product holds no multi-company data, stated here | OPEN |
| ENG-3 | 2026-10-04 | CTO review, Kamran agreed | C1 golden-file fixtures from regulator/real examples; C2 boundary tests for every calculation (engineering-controls) | OPEN |
| ENG-4 | 2026-10-04 | CTO review, Kamran agreed | R1 run-twice test for every patch, scheduled job, webhook, import; R2 migrate a restored copy of a long-lived site | OPEN |
| ENG-5 | 2026-10-04 | CTO review, Kamran agreed | R4 performance budget: time list views/heaviest reports on realistic volume with EXPLAIN; record in a QA exit report | OPEN |
| ENG-6 | 2026-10-04 | CTO review, Kamran agreed | D2 docs/RELEASE.md checklist + D3 DECISIONS.md exist and are current; D4 honest-limits section in each client guide | OPEN |
| TJ-1 | 2026-10-04 | Kamran, testing journey | Write docs/FLOWS.md (role→goal→steps→expected) for geotech_lab and a non-Admin browser walk per flow with walked/expected coverage (CLAUDE.md §4a) | OPEN |
| ENG-6a | 2026-10-04 | CTO review | docs/RELEASE.md and docs/DECISIONS.md skeletons created; fill DECISIONS.md from locked decisions; add honest-limits section to client guides | CLAIMED-DONE skeletons only, content owed 2026-10-04 |
| FLOW-2 | 2026-10-04 | gen_flows.py | Write the cross-document journeys section of docs/FLOWS.md from the guide/regulator form/hand examples, then walk every flow (generated + journeys) as single-role non-Admin with walked/expected counts | OPEN |
| LAB-BILL-1 | 2026-10-05 | CI red on every commit since 23 Sep; five test_billing tests failing | Cause: a new Sales Invoice starts with the SITE's default currency, and ERPNext falls back to the company's only when that is blank, so on a site whose default currency differs from the company's the invoice was in the wrong currency and refused against the debtors account (a production risk on any multi-currency site, not only a test artefact). billing.create_sales_invoice now clears the preset currency (customer's, else the company's, applies) and a regression test sets a different site default and asserts the invoice follows the company; mutation-checked | CLAIMED-DONE 2026-10-05: lab suite 44 + 135 OK locally on labtest.local (frappe+erpnext+lab_management), ruff clean; committed locally, NOT pushed - CI not yet seen green |
| LAB-SKIP-1 | 2026-10-05 | found while fixing LAB-BILL-1 | 7 skipTest calls (6 run as skipped) that report success without running: 4 need a fixed-asset Item + Asset Category (test_reports x3, test_charging_and_alerts), 2 need the desk tile (test_validation), 1 needs the seeded provisional Specification (test_specification). Each should CREATE its fixture, not skip (no-skips rule) | OPEN |
| LAB-MIG-SEAM-1 | 2026-09-04 | migrated from project_construction_2026_geotech_gap_register (Phase D, F14) | "Remaining work is the seam, not the lab: prove an internal test posts to Construction project cost and an external test invoices the customer (item 30), so it appears once in project costing per the central rule." | OPEN |
| LAB-MIG-TEMPLATES-1 | 2026-09-04 | migrated from project_construction_2026_geotech_gap_register ("Owed BY GEOTECH" 1) | Geotech still owes the signed first-release lab test-template list (items 32/93) -- a blocking prerequisite and a protection against scope creep. | OPEN |
| LAB-MIG-ROLES-1 | 2026-09-04 | migrated from project_construction_2026_geotech_gap_register (F16 + "Owed BY GEOTECH" 6) | Assign Lab Manager / the alert recipient role to real users: the lab's calibration alert was correct code with an empty recipient list and would notify nobody. Role assignment is part of acceptance. | OPEN |
| LAB-SITE-REPORT-1 | 2026-11-07 | Abdullahi via Kamran: "duplicate it ... one like that which is in the lab management site"; spec derived from this repo (CM ledger CM-DSR-LAB-DUPLICATE-1-SPEC) | New submittable Lab Site Report (LSR-.YYYY.-): optional Laboratory Job filling Client / Project / Location / Coordinates (server-side too); Client required unless the job is Internal Work; Engineers / Technicians on Site; Equipment Used on the lab's own Test Equipment rows with calibration status shown, not enforced; Samples Taken (must belong to the job); the three daily-survey questions; Labour; Photos; one per job (or client) per date and shift; "Lab Site Report" print format in the surveyors' layout; workspace + sidebar entry after Laboratory Job (patch lab_site_report_joins_the_lab). Roles: Lab Technician raises, Lab Coordinator/Manager submit. 15 tests in tests/test_lab_site_report.py; client-required rule mutation-checked. Not browser-walked; not deployed (no cloud lab site known). | CLAIMED-DONE 2026-11-07 (labtest.local) |
| LAB-MIGRATE-1 | 2026-11-07 | this session, session protocol step 2 | Migration of the source registers below is NOT complete. Done: the project_construction_2026_* registers are Geotech/CM registers already migrated into CM's ledger on 2026-10-28 (PROTO-1, 72 CM-MIG-* rows); their three lab-specific items are migrated above (LAB-MIG-*). Owed: read in full and migrate the 13 project_geotech_* and 4 project_lab_* registers (about 2,200 lines; project_lab_management.md alone is 603) -- most project_geotech_* items are likely already in CM's ledger, so each needs checking against it, not copying. | OPEN |
| LAB-INBOX-1 | 2026-11-07 | inbox.sh, this session | Owed, not done this session (the session was scoped to Kamran's action items): 7 ADVISORY-*.md files in the repo root to verify and answer (2026-09-24 testing-gaps, navigation-order, print-formats; 2026-09-25 option-space-status-flags-and-scheduled-jobs; 2026-09-26 pending; 2026-10-01 bench-env-broken; 2026-10-28 frappe-deep-app-audit), about 25 broadcasts unswept here (2026-10-09 to 2026-11-06, B184-B202), scanner hits (scan_declared_dependencies 1, scan_ci_swallowed_exit_codes 3) and portfolio_check hits (3 round(), 1 S2 no permission check, 3 S2 no type hints, 3 commit outside a guard). | OPEN |
| LAB-WT-1 | 2026-11-07 | git status, this session | Uncommitted changes in the working tree that this session did not make and left untouched: ADVISORY-books-research-2026-08-27.md deleted, scripts/scan_field_validation.py modified. Owner to confirm (likely an earlier session's advisory answer). | OPEN |
| LAB-CI-WS-1 | 2026-11-07 | CI red on f2c5bce at install-app, found by reading CI after the push | Every FRESH install of lab_management failed: setup/roles.py sync_workspace read `doc.app`, a field Frappe v16 removed from Workspace (absent on 16.51 and 16.55). Upgraded sites kept the old column, so local runs and labtest.local passed while CI's bare site raised AttributeError inside after_install. Last green CI was 192d7d4 (5 Oct); the defect predates this session. Fix: read with get(), set app only where the field exists. Proof: fresh local site install-app, then CI on the fix commit. | OPEN |
| LAB-CI-BORROW-1 | 2026-11-07 | CI on ee99e61, once install-app no longer crashed | Four tests in tests/test_charging_and_alerts.py built Laboratory Jobs with `frappe.db.get_value("Customer", {}, "name")` -- borrowing whatever Customer a site has. A bare CI site has none, so the job was refused ("needs a Client") and the tests errored; hidden since October because CI never got past install. Now built with ensure_customer(). Proof: the module, then the full suite (194 OK, the 6 existing LAB-SKIP-1 skips), on a fresh local site. | CLAIMED-DONE 2026-11-07 (labfresh7.local; CI on the fix commit) |

_Not yet migrated. The first geotech_lab session migrates every OPEN item from the source registers
below into this table, one row each, keeping the original wording and date, then notes
`MIGRATED <date>` here. Until then the source registers are the ledger._

## Source registers (all still in force until migrated and checked)
- [project_construction_2026](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026.md) — last touched 2026-07-20
- [project_construction_2026_action_items](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_action_items.md) — last touched 2026-08-10
- [project_construction_2026_action_plan_v2](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_action_plan_v2.md) — last touched 2026-09-04
- [project_construction_2026_build_state](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_build_state.md) — last touched 2026-07-21
- [project_construction_2026_client_deliverables](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_client_deliverables.md) — last touched 2026-08-10
- [project_construction_2026_client_documents_and_layout](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_client_documents_and_layout.md) — last touched 2026-08-10
- [project_construction_2026_cloud_testing](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_cloud_testing.md) — last touched 2026-08-09
- [project_construction_2026_doctype_parity_audit](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_doctype_parity_audit.md) — last touched 2026-08-11
- [project_construction_2026_estimation_boq_decision](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_estimation_boq_decision.md) — last touched 2026-08-09
- [project_construction_2026_flow_map](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_flow_map.md) — last touched 2026-08-09
- [project_construction_2026_geotech_gap_register](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_geotech_gap_register.md) — last touched 2026-09-04
- [project_construction_2026_inventory](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_inventory.md) — last touched 2026-07-21
- [project_construction_2026_must_have](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_must_have.md) — last touched 2026-07-20
- [project_construction_2026_open_items_11aug](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_open_items_11aug.md) — last touched 2026-08-11
- [project_construction_2026_parity_action_list](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_parity_action_list.md) — last touched 2026-08-11
- [project_construction_2026_presales_to_order_flow](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_presales_to_order_flow.md) — last touched 2026-08-10
- [project_construction_2026_retention_scope](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_retention_scope.md) — last touched 2026-08-28
- [project_construction_2026_sprint_plan](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_sprint_plan.md) — last touched 2026-09-04
- [project_construction_2026_test_infrastructure](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_test_infrastructure.md) — last touched 2026-08-11
- [project_construction_2026_training_videos](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_construction_2026_training_videos.md) — last touched 2026-08-08
- [project_geotech_accounting_dimensions_hidden](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_accounting_dimensions_hidden.md) — last touched 2026-09-06
- [project_geotech_chart_of_accounts](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_chart_of_accounts.md) — last touched 2026-08-07
- [project_geotech_cm_testing_guide_3oct](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_cm_testing_guide_3oct.md) — last touched 2026-10-03
- [project_geotech_engineering](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_engineering.md) — last touched 2026-08-02
- [project_geotech_fc_consultant_issues](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_fc_consultant_issues.md) — last touched 2026-08-28
- [project_geotech_master_setup_video_series](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_master_setup_video_series.md) — last touched 2026-08-16
- [project_geotech_product_fixes_17aug](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_product_fixes_17aug.md) — last touched 2026-08-17
- [project_geotech_requirements_doc](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_requirements_doc.md) — last touched 2026-07-24
- [project_geotech_roles_applied_3oct](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_roles_applied_3oct.md) — last touched 2026-10-03
- [project_geotech_scope_control](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_scope_control.md) — last touched 2026-08-02
- [project_geotech_site_only_visibility](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_site_only_visibility.md) — last touched 2026-10-03
- [project_geotech_video_library_17aug](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_video_library_17aug.md) — last touched 2026-08-17
- [project_geotech_video_refresh_29aug](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_geotech_video_refresh_29aug.md) — last touched 2026-08-29
- [project_lab_management](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_lab_management.md) — last touched 2026-08-04
- [project_lab_management_amend_twice_fixed_23sep](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_lab_management_amend_twice_fixed_23sep.md) — last touched 2026-09-23
- [project_lab_management_deliverables_16aug](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_lab_management_deliverables_16aug.md) — last touched 2026-08-16
- [project_lab_uploader_and_charts_30aug](/home/mkb_cma/.claude/projects/-home-mkb-cma-my-bench/memory/project_lab_uploader_and_charts_30aug.md) — last touched 2026-08-31
