# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Re-apply this app's DocType permissions from the shipped JSON.

`bench migrate` silently skips re-applying `tabDocPerm` for a DocType that
already exists, so a permission change made in the JSON reaches new installs
only. Every existing site keeps whatever it was created with -- which is how
an Authorised Signatory ended up unable to read the Test Method behind a
certificate they were signing.

Written to re-read the shipped JSON rather than hardcode rows, so it stays
correct if the matrix changes again, and re-runnable rather than one-shot:
running it twice leaves the same rows ([[oneshot patch]] lesson).
"""

import json
import os

import frappe

APP_DOCTYPES = (
	"Laboratory Job",
	"Laboratory Sample",
	"Test Method",
	"Test Worksheet",
	"Specification",
	"Laboratory Settings",
	"Lab Record",
)


def execute():
	base = frappe.get_app_path("lab_management", "lab_management", "doctype")

	for doctype in APP_DOCTYPES:
		slug = frappe.scrub(doctype)
		path = os.path.join(base, slug, f"{slug}.json")
		if not os.path.exists(path):
			continue

		with open(path) as f:
			shipped = json.load(f)

		permissions = shipped.get("permissions") or []
		if not permissions:
			continue

		frappe.db.delete("DocPerm", {"parent": doctype, "parenttype": "DocType"})

		# Every permission flag is zeroed before the shipped row is applied.
		# A new DocPerm carries Frappe's own defaults -- read, write and create
		# are 1 -- so a row that names only {"role": x, "read": 1} silently
		# grants write and create as well. That is privilege escalation
		# introduced by the patch meant to fix permissions, and it is invisible
		# unless the resulting matrix is read back.
		flags = [
			f.fieldname for f in frappe.get_meta("DocPerm").fields
			if f.fieldtype == "Check"
		]

		for idx, row in enumerate(permissions, start=1):
			perm = frappe.new_doc("DocPerm")
			for flag in flags:
				perm.set(flag, 0)
			perm.update(row)
			perm.parent = doctype
			perm.parenttype = "DocType"
			perm.parentfield = "permissions"
			perm.idx = idx
			perm.db_insert()

	frappe.clear_cache()
