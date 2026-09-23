# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Lab Record: a titled record with files attached, requested by the client
as a lab-side equivalent of Construction Management's Document. Same shape,
one difference -- "Document Type" becomes "Type", with lab-specific options.

These tests are the reachability half of the module completion standard: a
DocType with no sidebar entry, or one only a role-bypassing Administrator can
create, is unreachable however correct its schema is.
"""

import frappe
from frappe.tests.utils import FrappeTestCase


def ensure_coordinator(email="lab.coordinator@example.com"):
	if not frappe.db.exists("User", email):
		user = frappe.get_doc({
			"doctype": "User", "email": email, "first_name": "Lab", "last_name": "Coordinator",
			"send_welcome_email": 0,
		}).insert(ignore_permissions=True)
		user.append("roles", {"role": "Lab Coordinator"})
		user.save(ignore_permissions=True)
	return email


class TestLabRecord(FrappeTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_type_replaces_document_type_with_lab_options(self):
		meta = frappe.get_meta("Lab Record")
		self.assertIsNone(meta.get_field("document_type"))
		field = meta.get_field("record_type")
		self.assertEqual(field.label, "Type")
		self.assertIn("Test Record", field.options)
		self.assertIn("Sample Record", field.options)

	def test_the_workspace_and_sidebar_both_list_it(self):
		workspace = frappe.get_doc("Workspace", "Lab Management")
		self.assertIn("Lab Record", [link.link_to for link in workspace.links if link.link_to])

		sidebar = frappe.get_doc("Workspace Sidebar", "Lab Management")
		self.assertIn("Lab Record", [item.link_to for item in sidebar.items if item.link_to])

	def test_a_lab_coordinator_can_create_one_without_being_administrator(self):
		project = frappe.db.get_value("Project", {}, "name")
		if not project:
			self.skipTest("no Project on this site to attach a record to")

		frappe.set_user(ensure_coordinator())
		doc = frappe.get_doc({
			"doctype": "Lab Record",
			"name1": "Instrument calibration certificate",
			"project": project,
			"record_type": "Calibration Record",
		}).insert()

		self.assertTrue(doc.name.startswith("LREC-"))
		self.assertEqual(doc.status, "Current")

	def test_a_lab_technician_can_read_but_not_create(self):
		from lab_management.tests.test_worksheet_flow import ensure_technician

		frappe.set_user(ensure_technician())
		self.assertFalse(frappe.has_permission("Lab Record", "create"))
		self.assertTrue(frappe.has_permission("Lab Record", "read"))
