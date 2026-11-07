# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The Lab Site Report joins the lab's workspace and sidebar.

The doctype itself arrives with migrate; the navigation does not -- a shipped
workspace is not re-imported once its record exists, and the sidebar is a separate
record derived from it, so both are re-synced here (after_migrate does not run on
Frappe Cloud).
"""

import frappe


def execute():
	from lab_management.setup.roles import sync_workspace, sync_workspace_sidebar

	sync_workspace()
	sync_workspace_sidebar()
	frappe.clear_cache()
