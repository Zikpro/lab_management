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


def after_migrate():
	setup_roles()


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
