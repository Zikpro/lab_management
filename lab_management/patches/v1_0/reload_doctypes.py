# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Force this app's DocTypes to re-sync from their shipped JSON.

`bench migrate` is supposed to reimport a DocType whose file is newer than the
database row, and on this app it did not: fields added to Laboratory Settings
sat in the JSON, with a newer timestamp, and never reached the schema. The
symptom is nasty because everything reports success -- migrate exits clean,
the file is right, and the field simply is not there, so any code reading it
raises AttributeError on a site that looks correctly deployed.

A forced reload is cheap and idempotent, so it is done explicitly rather than
trusted to the timestamp comparison.
"""

import frappe

DOCTYPES = (
	"laboratory_settings",
	"laboratory_job",
	"laboratory_sample",
	"test_method",
	"test_worksheet",
	"specification",
	"specification_limit",
	"test_reading",
	"test_output",
	"test_equipment",
	"test_method_input",
	"test_method_formula",
	"test_method_acceptance",
	"lab_record",
	"lab_record_file",
)


def execute():
	for doctype in DOCTYPES:
		try:
			frappe.reload_doc("lab_management", "doctype", doctype, force=True)
		except Exception:
			# A doctype that does not exist on this site yet is not a failure;
			# model sync will create it. Anything else is worth seeing.
			frappe.log_error(
				title=f"Lab Management: could not reload {doctype}",
				message=frappe.get_traceback(),
			)

	frappe.clear_cache()
