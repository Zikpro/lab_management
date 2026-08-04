# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The two acceptance tests Geotech's own phased plan names.

    1. "A laboratory sample goes from request to an approved, numbered
        certificate. An internal test posts as an internal charge to the
        construction project."
    2. "A calibration expiry alert fires."

The certificate half of (1) lives in test_worksheet_flow; the internal charge
half and the whole of (2) are here.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from lab_management.tasks import check_calibration_expiry
from lab_management.tests.test_worksheet_flow import ensure_acv_method, ensure_technician


def account_of(root_type, company):
	return frappe.db.get_value(
		"Account", {"company": company, "root_type": root_type, "is_group": 0}, "name"
	)


class TestInternalCharge(FrappeTestCase):
	def setUp(self):
		self.company = frappe.db.get_default("company") or frappe.get_all("Company", limit=1)[0].name
		self.method = ensure_acv_method()
		self.settings = frappe.get_single("Laboratory Settings")

	def tearDown(self):
		frappe.db.rollback()

	def configure(self, rate=125.0):
		"""A laboratory that has switched internal charging on and priced its tests."""
		item = "Test Charge Item"
		if not frappe.db.exists("Item", item):
			frappe.get_doc({
				"doctype": "Item", "item_code": item, "item_name": item,
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
				"is_stock_item": 0,
			}).insert(ignore_permissions=True)

		price_list = frappe.db.get_value("Price List", {"selling": 1}, "name")
		if not frappe.db.exists("Item Price", {"item_code": item, "price_list": price_list}):
			frappe.get_doc({
				"doctype": "Item Price", "item_code": item,
				"price_list": price_list, "price_list_rate": rate,
			}).insert(ignore_permissions=True)

		frappe.db.set_value("Test Method", self.method, "result_item", item)
		self.settings.post_internal_charges = 1
		self.settings.internal_expense_account = account_of("Expense", self.company)
		self.settings.internal_recovery_account = account_of("Income", self.company)
		self.settings.internal_price_list = price_list
		self.settings.save(ignore_permissions=True)

	def make_internal_worksheet(self):
		company = getattr(self, "company", None) or (frappe.defaults.get_defaults().get("company") or frappe.db.get_value("Company", {}, "name"))
		project = frappe.get_all("Project", filters={"company": company}, limit=1)
		project = project[0].name if project else frappe.get_doc(
			{"doctype": "Project", "project_name": "Lab Charge Project", "company": company}
		).insert(ignore_permissions=True).name

		job = frappe.get_doc({
			"doctype": "Laboratory Job", "is_internal": 1, "project": project,
			"date_received": nowdate(),
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "Own stockpile", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)

		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": ensure_technician(), "date_tested": nowdate(),
		})
		doc.insert()
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 1
		doc.save()
		return doc, project

	def test_an_internal_test_posts_a_cost_to_its_project(self):
		self.configure(rate=125.0)
		doc, project = self.make_internal_worksheet()

		doc.submit()
		doc.reload()

		self.assertTrue(doc.certificate_no, "the certificate is still issued")
		self.assertTrue(doc.internal_charge_entry, "and the charge is posted")

		entry = frappe.get_doc("Journal Entry", doc.internal_charge_entry)
		self.assertEqual(entry.docstatus, 1)

		debit = next(r for r in entry.accounts if r.debit_in_account_currency)
		self.assertEqual(debit.debit_in_account_currency, 125.0)
		self.assertEqual(debit.project, project, "the cost carries the project")

		credit = next(r for r in entry.accounts if r.credit_in_account_currency)
		self.assertEqual(credit.credit_in_account_currency, 125.0)

	def test_cancelling_the_certificate_takes_the_cost_back_off(self):
		self.configure()
		doc, _project = self.make_internal_worksheet()
		doc.submit()
		doc.reload()
		entry_name = doc.internal_charge_entry

		doc.cancel()

		# reversed, not deleted -- the ledger keeps both sides visible
		self.assertEqual(frappe.db.get_value("Journal Entry", entry_name, "docstatus"), 2)

	def test_external_work_is_never_charged_to_a_project(self):
		self.configure()
		customer = frappe.db.get_value("Customer", {}, "name")
		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": customer, "date_received": nowdate(),
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "Client stockpile", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": ensure_technician(), "date_tested": nowdate(),
		})
		doc.insert()
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 1
		doc.save()
		doc.submit()
		doc.reload()

		self.assertTrue(doc.certificate_no)
		self.assertFalse(doc.internal_charge_entry, "client work is billed, not charged internally")

	def test_switching_charging_on_without_a_rate_fails_loudly(self):
		"""Opting in and then finding the cost silently absent is worse than
		being told at the point of authorisation."""
		self.configure()
		frappe.db.set_value("Test Method", self.method, "result_item", None)
		doc, _project = self.make_internal_worksheet()

		with self.assertRaises(frappe.ValidationError) as ctx:
			doc.submit()
		self.assertIn("rate", str(ctx.exception).lower())

	def test_charging_stays_off_until_it_is_switched_on(self):
		self.settings.post_internal_charges = 0
		self.settings.save(ignore_permissions=True)
		doc, _project = self.make_internal_worksheet()

		doc.submit()
		doc.reload()
		self.assertTrue(doc.certificate_no)
		self.assertFalse(doc.internal_charge_entry)


class TestCalibrationAlert(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def make_lab_asset(self, due):
		item = frappe.db.get_value("Item", {"is_fixed_asset": 1}, ["name", "asset_category"], as_dict=True)
		if not item:
			self.skipTest("no fixed-asset Item to build a test Asset from")
		company = frappe.db.get_default("company") or frappe.get_all("Company", limit=1)[0].name
		asset = frappe.get_doc({
			"doctype": "Asset", "asset_type": "Existing Asset", "asset_name": "Alert Test Balance",
			"item_code": item.name, "asset_category": item.asset_category, "company": company,
			"available_for_use_date": nowdate(), "purchase_date": nowdate(),
			"gross_purchase_amount": 1000, "net_purchase_amount": 1000,
		}).insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.set_value("Asset", asset.name, "custom_calibration_due", due)
		return asset

	def use_on_a_worksheet(self, asset):
		"""The alert only covers apparatus the laboratory actually uses."""
		method = ensure_acv_method()
		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": frappe.db.get_value("Customer", {}, "name"),
			"date_received": nowdate(),
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "x", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": method,
			"technician": ensure_technician(), "date_tested": nowdate(),
		})
		doc.append("equipment", {"asset": asset.name, "calibration_due": add_days(nowdate(), 365)})
		doc.insert()
		return doc

	def ensure_lab_manager(self):
		user = "lab.manager@example.com"
		if not frappe.db.exists("User", user):
			frappe.get_doc({
				"doctype": "User", "email": user, "first_name": "Lab", "last_name": "Manager",
				"send_welcome_email": 0,
			}).insert(ignore_permissions=True)
		u = frappe.get_doc("User", user)
		if "Lab Manager" not in [r.role for r in u.roles]:
			u.append("roles", {"role": "Lab Manager"})
			u.save(ignore_permissions=True)
		return user

	def test_an_expiring_calibration_alerts_the_lab_manager(self):
		user = self.ensure_lab_manager()
		asset = self.make_lab_asset(add_days(nowdate(), 3))   # inside the 14-day horizon
		self.use_on_a_worksheet(asset)

		check_calibration_expiry()

		alert = frappe.db.exists("Notification Log", {
			"for_user": user, "document_type": "Asset", "document_name": asset.name,
		})
		self.assertTrue(alert, "the laboratory is warned before the calibration lapses")

	def test_a_calibration_far_in_the_future_does_not_alert(self):
		user = self.ensure_lab_manager()
		asset = self.make_lab_asset(add_days(nowdate(), 200))
		self.use_on_a_worksheet(asset)

		check_calibration_expiry()

		self.assertFalse(frappe.db.exists("Notification Log", {
			"for_user": user, "document_type": "Asset", "document_name": asset.name,
		}))

	def test_the_same_asset_does_not_alert_twice_in_a_day(self):
		user = self.ensure_lab_manager()
		asset = self.make_lab_asset(add_days(nowdate(), 3))
		self.use_on_a_worksheet(asset)

		check_calibration_expiry()
		check_calibration_expiry()

		count = frappe.db.count("Notification Log", {
			"for_user": user, "document_type": "Asset", "document_name": asset.name,
		})
		self.assertEqual(count, 1, "a daily job must not stack duplicate alerts")


class TestSegregationOfDuties(FrappeTestCase):
	"""The person who ran a test cannot be the person who signs it off.

	Role permissions already stop a Lab Technician submitting at all. This
	covers the narrower case the roles alone do not: an Authorised Signatory
	who also runs tests. Tested as a real user, never as Administrator, since
	Administrator bypasses permission checks and would report a false pass.
	"""

	def setUp(self):
		self.method = ensure_acv_method()
		self.signatory = self.ensure_signatory()

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def ensure_signatory(self, email="signatory@example.com"):
		if not frappe.db.exists("User", email):
			user = frappe.get_doc({
				"doctype": "User", "email": email, "first_name": "Auth", "last_name": "Signatory",
				"send_welcome_email": 0,
			}).insert(ignore_permissions=True)
			for role in ("Authorised Signatory", "Lab Technician"):
				user.append("roles", {"role": role})
			user.save(ignore_permissions=True)
		return email

	def make_worksheet(self, technician):
		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": frappe.db.get_value("Customer", {}, "name"),
			"date_received": nowdate(),
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "SoD probe", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": technician, "date_tested": nowdate(),
		})
		doc.insert(ignore_permissions=True)
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 1
		doc.save(ignore_permissions=True)
		return doc

	def test_a_signatory_cannot_authorise_a_test_they_ran_themselves(self):
		doc = self.make_worksheet(technician=self.signatory)
		frappe.set_user(self.signatory)

		with self.assertRaises(frappe.ValidationError) as ctx:
			doc.submit()
		self.assertIn("authorise", str(ctx.exception).lower())

		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value("Test Worksheet", doc.name, "docstatus"), 0)
		self.assertFalse(frappe.db.get_value("Test Worksheet", doc.name, "certificate_no"))

	def test_a_signatory_can_authorise_someone_elses_test(self):
		doc = self.make_worksheet(technician=ensure_technician())
		frappe.set_user(self.signatory)

		doc.submit()
		doc.reload()

		self.assertTrue(doc.certificate_no)
		self.assertNotEqual(doc.technician, doc.authorised_by)

	def test_a_laboratory_may_relax_it_deliberately(self):
		"""A one-person laboratory can switch to Warn, but must choose to."""
		settings = frappe.get_single("Laboratory Settings")
		settings.self_authorisation_action = "Warn"
		settings.save(ignore_permissions=True)

		doc = self.make_worksheet(technician=self.signatory)
		frappe.set_user(self.signatory)
		doc.submit()
		doc.reload()

		self.assertTrue(doc.certificate_no)
