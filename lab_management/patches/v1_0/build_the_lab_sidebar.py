# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The Lab Management sidebar had one item on the client's site.

The workspace lists all six forms and all six reports and always has. The
SIDEBAR is a separate record, and this app never built one — so it was whatever
Frappe left behind: four items on the development bench, and on the client's
site the bare "Home". Standing in Lab Management, there was no way to reach
Laboratory Job, Laboratory Settings, Specification, or any report at all.

Reported by the client, found on Frappe Cloud rather than locally, which is
exactly how this class of defect behaves: a development site made earlier by
hand looks fine.

A patch because after_migrate does not run on Frappe Cloud and sidebar sync only
creates.
"""

import frappe


def execute():
	from lab_management.setup.roles import remove_orphan_sidebars, sync_workspace_sidebar

	# The orphan goes first: while it exists the desk can resolve the module to
	# a sidebar holding nothing but Home.
	for step in (remove_orphan_sidebars, sync_workspace_sidebar):
		try:
			step()
		except Exception:
			frappe.log_error(
				title="Lab sidebar sync step failed", message=frappe.get_traceback())
