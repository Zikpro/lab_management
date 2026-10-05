# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""A Lab Record no longer needs a Project.

Not every record belongs to a project: calibration records, method statements
and correspondence are lab-wide. The field shipped mandatory, and the client could
not undo that themselves -- Customize Form refuses "Not allowed to disable
Mandatory for standard fields" -- so it can only be changed here.

Reload by patch, because a patch is what a Frappe Cloud site is guaranteed to run.
"""

import frappe


def execute():
	frappe.reload_doc("lab_management", "doctype", "lab_record", force=True)
	frappe.clear_cache(doctype="Lab Record")
