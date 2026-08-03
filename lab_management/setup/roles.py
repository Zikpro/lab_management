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


def after_install():
	setup_roles()
	sync_workspace()
	backfill_reading_taken()
	seed_methods_if_never_seeded()
	ensure_asset_calibration_field()
	ensure_settings_defaults()
	seed_provisional_specification()


def after_migrate():
	setup_roles()
	sync_workspace()
	backfill_reading_taken()
	seed_methods_if_never_seeded()
	ensure_asset_calibration_field()
	ensure_settings_defaults()
	seed_provisional_specification()
	ensure_billing_link_fields()


def ensure_billing_link_fields():
	"""Trace an invoice line back to the test it billed.

	Without these an invoice is just amounts: nobody can answer "which
	certificate is this line?" when a client queries it, and the app has no
	way to tell an already-billed test from a new one. Created here rather
	than exported as fixtures so a site that installed earlier picks them up
	on migrate, same as the calibration field.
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
		name = f"{spec['dt']}-{spec['fieldname']}"
		if frappe.db.exists("Custom Field", name):
			continue
		frappe.get_doc({"doctype": "Custom Field", **spec}).insert(ignore_permissions=True)
		created = True

	if created:
		frappe.clear_cache()


def seed_provisional_specification():
	"""Starting limits, seeded once as ordinary editable data."""
	from lab_management.setup.specifications import seed_provisional_specification as seed

	if frappe.db.exists("DocType", "Specification"):
		seed()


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
	}

	# Laboratory Settings is a Single: it has no table of its own, its values
	# live in tabSingles, so has_column would always be false here.
	meta = frappe.get_meta("Laboratory Settings")
	missing = {
		field: default
		for field, default in required_defaults.items()
		if meta.has_field(field)
		and not frappe.db.get_single_value("Laboratory Settings", field)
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
	before = (doc.app, doc.icon, doc.type, doc.content, len(doc.links), len(doc.shortcuts))

	doc.app = shipped["app"]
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

	if before != (doc.app, doc.icon, doc.type, doc.content, len(doc.links), len(doc.shortcuts)):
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
	"""Load the laboratory's test methods on a site that has none.

	Runs on migrate as well as install, because an install that failed part
	way through leaves a site with the doctypes and no methods and nothing
	would ever put them there -- a fresh install must not depend on a
	patch that only ever runs on upgrade.

	Guarded on the site having no methods at all rather than on each method
	individually: once the laboratory has a library, it is theirs. A manager
	who retires a method must not find it back after the next deployment.
	"""
	if frappe.db.count("Test Method"):
		return

	from lab_management.setup.test_methods import seed_test_methods

	created = seed_test_methods()
	if created:
		frappe.db.commit()
		print(f"Lab Management: seeded {len(created)} test methods")
