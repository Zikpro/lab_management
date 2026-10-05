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
