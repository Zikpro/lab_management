# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Lab Management had no Reports card on the client's site.

The workspace ships three cards -- Testing, Methods & Settings, Reports -- and
six report links. On erp.geotech.so the sidebar listed the reports and the PAGE
did not: Testing and Methods & Settings and nothing else.

Migrate never overwrites a Workspace that already exists, so every change to the
shipped JSON reaches new installs only. sync_workspace() exists precisely to
close that gap and is wired to after_migrate -- WHICH DOES NOT RUN ON FRAPPE
CLOUD. The sidebar was given a patch of its own when it was found short; the
workspace page was not, so it stayed as first shipped.

The same shape as the sidebar defect, in the same app, found the same way: by
the client looking at their own site while the development bench looked correct.

A patch, because a patch is the only thing that reliably runs on a deploy.
"""

import frappe


def execute():
	from lab_management.setup.roles import sync_workspace

	try:
		sync_workspace()
	except Exception:
		frappe.log_error(
			title="Lab workspace sync failed", message=frappe.get_traceback())
