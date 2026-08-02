# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Laboratory roles.

A certificate is only defensible if the person who ran the test is not the
person who approved it. These five roles exist to make that separation real,
and are created on install and re-checked on every migrate so an existing site
picks up later additions without needing a one-shot patch.
"""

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


def after_migrate():
	setup_roles()
	sync_workspace()
	backfill_reading_taken()


def sync_workspace():
	"""Keep the workspace's app and icon correct on sites that already have it.

	Migrate will not overwrite a Workspace record that already exists, so a
	change to the shipped JSON reaches new installs only. A workspace with no
	app is orphaned -- present in the database, invisible in every sidebar.
	"""
	if not frappe.db.exists("Workspace", "Lab Management"):
		return

	desired = {"app": "lab_management", "icon": "tool", "public": 1}
	current = frappe.db.get_value("Workspace", "Lab Management", list(desired), as_dict=True)

	changed = {k: v for k, v in desired.items() if current.get(k) != v}
	if changed:
		frappe.db.set_value("Workspace", "Lab Management", changed)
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
