# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Laboratory roles.

A certificate is only defensible if the person who ran the test is not the
person who approved it. These five roles exist to make that separation real,
and are created on install and re-checked on every migrate so an existing site
picks up later additions without needing a one-shot patch.
"""

import json

import frappe

LAB_ROLES = (
	("Lab Technician", "Registers samples and records readings."),
	("Technical Reviewer", "Checks a technician's work before it can be authorised."),
	("Authorised Signatory", "Authorises results and issues certificates."),
	("Lab Coordinator", "Runs the job queue: receipt, assignment, turnaround."),
	("Lab Manager", "Owns test methods, formulas, acceptance limits and calibration."),
)


#: Every step that reconciles a site to what this app currently ships.
#: One list, iterated by both hooks -- two hand-maintained copies had already
#: diverged, and the fresh-install path was missing the billing custom fields
#: that billing.py writes to on every invoice.
SETUP_STEPS = (
	"setup_roles",
	"sync_workspace",
	"remove_orphan_sidebars",
	"sync_workspace_sidebar",
	"backfill_reading_taken",
	"seed_methods_if_never_seeded",
	"ensure_asset_calibration_field",
	"ensure_settings_defaults",
	"seed_provisional_specification",
	"ensure_billing_link_fields",
	"sync_desktop_icon",
)


def run_setup():
	for step in SETUP_STEPS:
		globals()[step]()


def after_install():
	run_setup()


def after_migrate():
	run_setup()


def seed_provisional_specification():
	"""Starting limits, seeded once as ordinary editable data."""
	from lab_management.setup.specifications import seed_provisional_specification as seed

	if frappe.db.exists("DocType", "Specification"):
		seed()


def sync_desktop_icon():
	"""Keep this app's desk tile showing this app's logo.

	Frappe writes the Desktop Icon once, when it first sees the app, and never
	revisits it -- so a site installed before the logo hook pointed anywhere
	real keeps the frappe-framework placeholder forever. That is exactly what
	test101 was showing. Same gap this app already documents for Workspaces;
	it just was not applied to its own tile.

	`link_type` matters as much as the logo. This app's tile was left
	**External**, so the apps screen rendered it as an absolute URL with
	target="_blank" -- clicking Lab Management opened a second tab and left the
	first one behind, while Construction Management, whose tile says
	**Workspace Sidebar**, navigated in place to /desk/...?sidebar=... . Two
	tabs onto the same desk is not a cosmetic difference: the sidebar, the
	route and the back button all stop agreeing with each other. This app is
	workspace-backed like any other desk app, so External was simply wrong.
	"""
	details = (frappe.get_hooks("add_to_apps_screen", app_name="lab_management") or [None])[0]
	if not details:
		return

	if not frappe.db.exists("Desktop Icon", "Lab Management"):
		# Frappe creates the tile once, at first install. If it is missing the
		# app is invisible on the desk however well it works underneath.
		frappe.get_doc({
			"doctype": "Desktop Icon", "label": "Lab Management",
			"app": "lab_management", "icon_type": "App",
			"logo_url": details.get("logo"), "link": details.get("route"),
			"link_type": "Workspace Sidebar",
			"standard": 0,
		}).insert(ignore_permissions=True)
		frappe.clear_cache()
		return

	current = frappe.db.get_value(
		"Desktop Icon", "Lab Management", ["logo_url", "link", "link_type"], as_dict=True
	)
	wanted = {
		"logo_url": details.get("logo"),
		"link": details.get("route"),
		"link_type": "Workspace Sidebar",
	}
	changed = {k: v for k, v in wanted.items() if v and current.get(k) != v}
	if changed:
		frappe.db.set_value("Desktop Icon", "Lab Management", changed)
		frappe.clear_cache()


def ensure_billing_link_fields():
	"""Trace an invoice line back to the test it billed.

	Without these an invoice is amounts and nothing else: nobody can answer
	"which certificate is this line?" when a client queries it, and the app
	cannot tell an already-billed test from a new one. Created here rather
	than exported as fixtures so a site installed earlier picks them up on
	migrate, same as the calibration field.
	"""
	wanted = [
		{
			"dt": "Sales Invoice", "fieldname": "lab_job", "label": "Laboratory Job",
			"fieldtype": "Link", "options": "Laboratory Job",
			"insert_after": "po_no", "read_only": 1, "no_copy": 1,
		},
		{
			"dt": "Sales Invoice Item", "fieldname": "lab_test_worksheet",
			"label": "Test Worksheet", "fieldtype": "Link", "options": "Test Worksheet",
			"insert_after": "item_name", "read_only": 1, "no_copy": 1,
		},
	]

	created = False
	for spec in wanted:
		if frappe.db.exists("Custom Field", f"{spec['dt']}-{spec['fieldname']}"):
			continue
		frappe.get_doc({"doctype": "Custom Field", **spec}).insert(ignore_permissions=True)
		created = True

	if created:
		frappe.clear_cache()


def ensure_settings_defaults():
	"""Give newly-added mandatory settings their default on a site that
	already has the Singleton.

	A DocField `default` is applied when a record is created. Laboratory
	Settings is a Singleton created at install, so a mandatory field added
	afterwards lands on it unset -- and then the record cannot be saved at
	all, MandatoryError, including by the code trying to repair it. Same
	shape as the Workspace fixture problem: sync creates, it does not
	reconcile.
	"""
	required_defaults = {
		"self_authorisation_action": "Block",
		"calibration_expiry_action": "Block",
		"failed_acceptance_action": "Warn",
		"provisional_verdict_action": "Print with caveat",
		"provisional_verdict_note": (
			"Assessed against provisional limits. These have not been confirmed "
			"against the specification governing this job."
		),
		"unassessed_note": (
			"Reported without assessment: no acceptance limit is configured for this test."
		),
		# These carry a plain DocField `default`, which only applies at record
		# creation. Found empty on a long-lived site (default_specimen_count
		# missing meant validate_counts() refused every single save of this
		# Singleton, however unrelated the change), so they get the same
		# backfill as the fields above rather than trusting the JSON default
		# to have reached the row.
		"default_specimen_count": 2,
		"default_rounding_precision": 2,
		"standard_turnaround_days": 5,
		"sample_retention_days": 90,
		"sample_naming_series": "GEO-.#####",
		"certificate_naming_series": "CERT-.YYYY.-.####",
		# NOT calibration_alert_days: it has no JSON default on purpose --
		# left blank, `check_calibration()` honours that as "use the 14-day
		# DEFAULT_ALERT_DAYS constant", and calibration_alert_days = 0 is a
		# deliberate "alert immediately" setting seen on Frappe Cloud. Either
		# reading here would be wrong; only a genuinely-missing row is safe to
		# fill, and this field's genuinely-missing state is not a defect.
	}

	# Laboratory Settings is a Single: it has no table of its own, its values
	# live in tabSingles, so has_column would always be false here.
	#
	# Row-missing, not a truthiness (or even an `is None`) check on the
	# returned value: `frappe.db.get_single_value` casts an absent Int/Check
	# field through cint/cint, so a genuinely-missing row and a deliberate 0
	# are BOTH read back as 0 -- there is no way to tell them apart once the
	# value has passed through that cast. default_rounding_precision = 0 and
	# calibration_alert_days = 0 are both legitimate values, and a truthiness
	# check here would rewrite either on every migrate -- the same falsy-zero
	# class this app already fixed once in the report filters (Calibration
	# Due "within 0 days"). Reading the Singles row directly, before any
	# type cast, is the only way to see "no row" as anything other than 0.
	meta = frappe.get_meta("Laboratory Settings")
	present = {
		row[0]
		for row in frappe.db.sql(
			"select field from tabSingles where doctype=%s", ("Laboratory Settings",)
		)
	}
	missing = {
		field: default
		for field, default in required_defaults.items()
		if meta.has_field(field) and field not in present
	}
	if missing:
		for field, default in missing.items():
			frappe.db.set_single_value("Laboratory Settings", field, default)
		frappe.clear_cache()


def ensure_asset_calibration_field():
	"""The calibration date an Apparatus row falls back to when the
	technician does not type one on the worksheet itself.

	A compression machine or a balance is calibrated once and used on many
	worksheets afterwards, so its due date belongs on the Asset, not retyped
	every time. Created here rather than shipped as a fixture export so an
	existing site picks it up on the next migrate the same way a fresh
	install does, and so a restore from a backup taken before this field
	existed repairs itself.
	"""
	if frappe.db.exists("Custom Field", "Asset-custom_calibration_due"):
		return

	frappe.get_doc({
		"doctype": "Custom Field",
		"dt": "Asset",
		"fieldname": "custom_calibration_due",
		"label": "Calibration Due",
		"fieldtype": "Date",
		"insert_after": "asset_type",
	}).insert(ignore_permissions=True)
	frappe.clear_cache(doctype="Asset")


def sync_workspace():
	"""Keep the shipped workspace in step with the database.

	Migrate will not overwrite a Workspace record that already exists, so
	every change to the shipped JSON -- the app it belongs to, its icon, and
	the links and shortcuts that make it more than an empty page -- reaches
	new installs only. A workspace with no app is orphaned, present in the
	database and invisible in every sidebar; a workspace with no links is
	visible and useless, which is how this one first shipped.
	"""
	if not frappe.db.exists("Workspace", "Lab Management"):
		return

	source = frappe.get_app_path(
		"lab_management", "lab_management", "workspace", "lab_management", "lab_management.json"
	)
	with open(source) as f:
		shipped = json.load(f)

	doc = frappe.get_doc("Workspace", "Lab Management")
	# Frappe v16 dropped Workspace.app. A site upgraded from an older version still
	# has the column, so `doc.app` worked there -- and raised AttributeError on every
	# FRESH install, failing install-app itself (CI, 7 Nov 2026). Read it with get(),
	# and set it only where the field still exists.
	has_app = doc.meta.has_field("app")
	before = (doc.get("app"), doc.icon, doc.type, doc.content, len(doc.links), len(doc.shortcuts))

	if has_app:
		doc.app = shipped.get("app")
	doc.icon = shipped["icon"]
	# v16 made this mandatory and the workspace shipped without it, which
	# leaves the record unsaveable and the page empty.
	doc.type = shipped.get("type") or "Workspace"
	doc.indicator_color = shipped.get("indicator_color")
	doc.public = 1
	doc.content = shipped["content"]

	# The navigation is ours to define; anything a user pinned lives on their
	# own private workspace, not on this one.
	doc.set("links", [])
	for row in shipped["links"]:
		doc.append("links", row)
	doc.set("shortcuts", [])
	for row in shipped["shortcuts"]:
		doc.append("shortcuts", row)

	if before != (doc.get("app"), doc.icon, doc.type, doc.content, len(doc.links), len(doc.shortcuts)):
		doc.save(ignore_permissions=True)
		frappe.clear_cache()


def setup_roles():
	for role_name, _description in LAB_ROLES:
		if frappe.db.exists("Role", role_name):
			continue

		frappe.get_doc(
			{
				"doctype": "Role",
				"role_name": role_name,
				"desk_access": 1,
				"search_bar": 1,
				"notifications": 1,
				"list_sidebar": 1,
				"form_sidebar": 1,
				"timeline": 1,
				"dashboard": 1,
			}
		).insert(ignore_permissions=True)


def backfill_reading_taken():
	"""Mark pre-existing readings as taken where the number proves it.

	The has_value flag was added after the first worksheets were written, so
	rows recorded before it exist with the flag at 0 and a real measurement in
	value. Left alone they would read as never taken and would block those
	worksheets from ever being submitted. A non-zero value is proof enough of
	entry; a stored zero is genuinely ambiguous and is left flagged as not
	taken, so it fails closed and asks the technician rather than certifying a
	number nobody measured.

	Runs on every migrate rather than once, so a site restored from a backup
	taken before the flag existed is repaired too.
	"""
	if not frappe.db.has_column("Test Reading", "has_value"):
		return

	frappe.db.sql("""
		UPDATE `tabTest Reading`
		SET has_value = 1
		WHERE has_value = 0 AND value != 0
	""")


def seed_methods_if_never_seeded():
	"""Offer each shipped method to the site exactly once, ever.

	Two failures to avoid at the same time. Seeding only when the site has no
	methods at all means a method added in a later release never reaches a
	laboratory that is already running -- so the twenty-first test would sit
	in the code and never appear. Seeding whatever is missing means a method
	the laboratory deliberately retired comes back on the next deployment,
	which is worse: it re-arms a test somebody decided to stop offering.

	So the site records the names it has already been offered. A name in that
	ledger is never offered again, whether it is still there or was retired.
	A name absent from it is new, and arrives.
	"""
	from lab_management.setup.test_methods import ALL_METHODS, build

	offered = set()
	stored = frappe.db.get_single_value("Laboratory Settings", "seeded_methods")
	if stored:
		try:
			offered = set(json.loads(stored))
		except ValueError:
			offered = set()

	# A site seeded before this ledger existed has methods but no record of
	# them; treat what is already there as offered rather than re-creating it.
	if not offered and frappe.db.count("Test Method"):
		offered = set(frappe.get_all("Test Method", pluck="test_name"))

	created = []
	for spec, stream in ALL_METHODS:
		if spec["test_name"] in offered:
			continue
		if frappe.db.exists("Test Method", {"test_name": spec["test_name"]}):
			offered.add(spec["test_name"])
			continue

		doc = build(spec, stream)
		doc.insert(ignore_permissions=True)
		doc.submit()
		created.append(doc.name)
		offered.add(spec["test_name"])

	frappe.db.set_single_value(
		"Laboratory Settings", "seeded_methods", json.dumps(sorted(offered))
	)
	if created:
		frappe.db.commit()
		print(f"Lab Management: seeded {len(created)} test methods")
	return created


def sync_workspace_sidebar():
	"""Give the desk sidebar the whole module, from the workspace it already has.

	The sidebar is a SEPARATE record from the workspace, and this app never
	built one — so it was whatever Frappe happened to leave behind. On the
	development bench that was four items; on the client's site it was one, the
	bare "Home". Every form and all six reports were unreachable from the
	sidebar of the module they belong to, while the workspace listed them
	correctly all along. Two navigations for one app, and the incomplete one is
	the one a user stands in.

	Derived from the workspace's own links rather than a second hand-written
	list. Construction Management keeps two and they have to be edited in step;
	one definition cannot disagree with itself. A Card Break becomes a section
	heading, a Link becomes a link, and anything the site does not actually have
	is skipped so no dead entry is drawn.

	Rewritten here rather than shipped as a fixture because Workspace Sidebar
	sync only CREATES: editing a shipped JSON changes nothing where the record
	already exists. Idempotent — identical content is left alone so migrate does
	not churn the record.
	"""
	name = "Lab Management"

	workspace = frappe.get_doc("Workspace", name) if frappe.db.exists("Workspace", name) else None
	if not workspace:
		return

	if not frappe.db.exists("Workspace Sidebar", name):
		frappe.get_doc({
			"doctype": "Workspace Sidebar",
			"title": name,
			"module": "Lab Management",
			"app": "lab_management",
			"standard": 1,
		}).insert(ignore_permissions=True)

	doc = frappe.get_doc("Workspace Sidebar", name)

	# Frappe keeps only the sidebars whose app matches the current one. Shipped
	# with app unset, this was filtered out entirely and the desk fell back to a
	# derived list -- which is why a list view and the workspace disagreed.
	if doc.app != "lab_management":
		doc.app = "lab_management"
		doc.save(ignore_permissions=True)
		doc.reload()

	wanted = [("Link", name, "Workspace", name, "home")]
	for link in workspace.links:
		if link.type == "Card Break":
			wanted.append(("Section Break", link.label, None, None, None))
			continue
		if not link.link_to:
			continue
		target = "DocType" if link.link_type == "DocType" else link.link_type
		if not frappe.db.exists(target, link.link_to):
			continue
		wanted.append(("Link", link.label, link.link_type, link.link_to, None))

	current = [(r.type, r.label, r.link_type, r.link_to) for r in doc.items]
	if current == [(t, l, lt, to) for t, l, lt, to, _i in wanted]:
		return

	doc.set("items", [])
	in_group = False
	for row_type, label, link_type, link_to, icon in wanted:
		row = {"type": row_type, "label": label, "link_type": link_type,
		       "link_to": link_to, "icon": icon}
		if row_type == "Section Break":
			# Section Break alone renders nothing; indent is what makes the desk
			# draw it as a group header.
			row.update({"indent": 1, "collapsible": 1, "keep_closed": 1, "show_arrow": 1})
			in_group = True
		elif in_group:
			row["child"] = 1
		doc.append("items", row)

	doc.save(ignore_permissions=True)
	frappe.clear_cache()


def remove_orphan_sidebars():
	"""Delete sidebar records for this module that are not the canonical one.

	The trap Construction Management documents: a site can carry two Workspace
	Sidebar records for one module, and the desk may resolve to the stale one --
	which holds nothing but Home, so every doctype looks missing while the real
	record is complete.
	"""
	for row in frappe.get_all(
		"Workspace Sidebar", filters={"module": "Lab Management"}, fields=["name", "app"]
	):
		if row.name == "Lab Management":
			continue
		frappe.delete_doc("Workspace Sidebar", row.name, force=True, ignore_permissions=True)
		print(f"removed orphan sidebar {row.name!r}")
