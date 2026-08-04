# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Internal work must know which project pays for it.

The form's own description on Project reads "Required for internal work,
optional otherwise" -- but nothing enforced that until now. An internal job
saved with no project has nowhere for its internal charge to post to, and
the record could not even show a sensible title afterwards: title_field was
"customer", which is exactly the field internal work leaves blank.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate


class TestLaboratoryJob(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_internal_work_without_a_project_is_rejected(self):
		doc = frappe.get_doc({
			"doctype": "Laboratory Job", "is_internal": 1, "date_received": nowdate(),
		})
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_internal_work_with_a_project_saves(self):
		# The project has to belong to the company the job posts against, or
		# ERPNext refuses it. Picking the first project on the site is fine on a
		# single-company bench and wrong everywhere else.
		company = (frappe.defaults.get_defaults().get("company") or frappe.db.get_value("Company", {}, "name"))
		project = frappe.get_all("Project", filters={"company": company}, limit=1)
		if not project:
			project = [
				frappe.get_doc({
					"doctype": "Project",
					"project_name": "Test Lab Project",
					"company": company,
				}).insert(ignore_permissions=True)
			]
		project_name = project[0].name

		doc = frappe.get_doc({
			"doctype": "Laboratory Job", "is_internal": 1, "project": project_name,
			"date_received": nowdate(),
		}).insert(ignore_permissions=True)

		self.assertEqual(doc.project, project_name)

	def test_external_work_still_needs_a_customer_not_a_project(self):
		doc = frappe.get_doc({
			"doctype": "Laboratory Job", "is_internal": 0, "date_received": nowdate(),
		})
		self.assertRaises(frappe.ValidationError, doc.insert)
