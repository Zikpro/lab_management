# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The operational reports, proved against data planted to be found.

A report that returns no rows looks the same whether the laboratory is up to
date or the query is broken. Each test here plants exactly the row the report
is supposed to catch and asserts it comes back, so an empty result later means
an empty laboratory rather than a broken report.
"""

import frappe
from frappe.desk.query_report import run
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate

from lab_management.tests.test_worksheet_flow import ensure_acv_method, ensure_customer, ensure_technician


def rows_of(report, filters=None):
	return run(report, filters=filters or {}, ignore_prepared_report=True).get("result") or []


class TestOperationalReports(FrappeTestCase):
	def setUp(self):
		self.customer = ensure_customer()
		self.method = ensure_acv_method()
		self.technician = ensure_technician()

	def tearDown(self):
		frappe.db.rollback()

	def make_job(self, **kwargs):
		values = {
			"doctype": "Laboratory Job", "customer": self.customer,
			"date_received": nowdate(),
		}
		values.update(kwargs)
		return frappe.get_doc(values).insert(ignore_permissions=True)

	def make_sample(self, job, **kwargs):
		values = {
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "Report fixture", "date_sampled": nowdate(),
		}
		values.update(kwargs)
		return frappe.get_doc(values).insert(ignore_permissions=True)

	def make_worksheet(self, sample, filled=True):
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		})
		doc.insert()
		if filled:
			for row in doc.readings:
				row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
				row.has_value = 1
			doc.save()
		return doc

	# ------------------------------------------------------------ awaiting

	def test_an_untested_sample_shows_as_awaiting_testing(self):
		job = self.make_job()
		sample = self.make_sample(job)

		found = [r for r in rows_of("Samples Awaiting Testing") if r.get("sample") == sample.name]
		self.assertEqual(len(found), 1)
		self.assertEqual(found[0]["customer"], self.customer)

	def test_a_certified_sample_drops_off_the_awaiting_list(self):
		job = self.make_job()
		sample = self.make_sample(job)
		self.make_worksheet(sample).submit()

		names = [r.get("sample") for r in rows_of("Samples Awaiting Testing")]
		self.assertNotIn(sample.name, names, "certified work is no longer waiting")

	# ------------------------------------------------------------- overdue

	def test_a_job_past_its_promised_date_is_overdue(self):
		job = self.make_job(
			date_received=add_days(nowdate(), -30),
			required_by=add_days(nowdate(), -10),
		)

		found = [r for r in rows_of("Overdue Laboratory Jobs") if r.get("job") == job.name]
		self.assertEqual(len(found), 1, "an overdue job must be caught")
		self.assertEqual(found[0]["days_overdue"], 10)

	def test_a_job_still_within_turnaround_is_not_overdue(self):
		job = self.make_job(required_by=add_days(nowdate(), 5))

		names = [r.get("job") for r in rows_of("Overdue Laboratory Jobs")]
		self.assertNotIn(job.name, names)

	def test_a_completed_job_is_never_chased(self):
		job = self.make_job(
			date_received=add_days(nowdate(), -30),
			required_by=add_days(nowdate(), -10),
			status="Completed",
		)
		names = [r.get("job") for r in rows_of("Overdue Laboratory Jobs")]
		self.assertNotIn(job.name, names)

	# ------------------------------------------------------- authorisation

	def test_a_finished_but_unsigned_worksheet_is_queued_for_a_signatory(self):
		job = self.make_job()
		sample = self.make_sample(job)
		doc = self.make_worksheet(sample)

		found = [r for r in rows_of("Worksheets Awaiting Authorisation") if r.get("worksheet") == doc.name]
		self.assertEqual(len(found), 1)

	def test_a_half_filled_worksheet_is_not_yet_waiting_on_anyone(self):
		"""Results are what say the bench work is done."""
		job = self.make_job()
		sample = self.make_sample(job)
		doc = self.make_worksheet(sample, filled=False)

		names = [r.get("worksheet") for r in rows_of("Worksheets Awaiting Authorisation")]
		self.assertNotIn(doc.name, names)

	# ---------------------------------------------------------- turnaround

	def test_turnaround_is_measured_from_receipt_not_from_testing(self):
		"""A sample that sat on a shelf was still late from the client's side."""
		job = self.make_job(date_received=add_days(nowdate(), -6))
		sample = self.make_sample(job)
		doc = self.make_worksheet(sample)
		doc.submit()
		doc.reload()

		found = [r for r in rows_of("Laboratory Turnaround") if r.get("worksheet") == doc.name]
		self.assertEqual(len(found), 1)
		self.assertEqual(found[0]["turnaround_days"], 6)
		self.assertEqual(found[0]["certificate_no"], doc.certificate_no)

	# --------------------------------------------------------- calibration

	def test_apparatus_running_out_of_calibration_is_listed(self):
		item = frappe.db.get_value("Item", {"is_fixed_asset": 1}, ["name", "asset_category"], as_dict=True)
		if not item:
			self.skipTest("no fixed-asset Item to build a test Asset from")

		company = frappe.db.get_default("company") or frappe.get_all("Company", limit=1)[0].name
		asset = frappe.get_doc({
			"doctype": "Asset", "asset_name": "Report Test Sieve",
			"item_code": item.name, "asset_category": item.asset_category, "company": company,
			"available_for_use_date": nowdate(), "purchase_date": nowdate(),
			"gross_purchase_amount": 500, "net_purchase_amount": 500,
		}).insert(ignore_permissions=True, ignore_mandatory=True)
		# in calibration when it was used, lapsed since -- which is exactly the
		# situation this report exists to surface. Setting it expired first
		# would just be blocked at the point of use, as it should be.
		frappe.db.set_value("Asset", asset.name, "custom_calibration_due", add_days(nowdate(), 30))

		job = self.make_job()
		sample = self.make_sample(job)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		})
		doc.append("equipment", {"asset": asset.name})
		doc.insert()

		frappe.db.set_value("Asset", asset.name, "custom_calibration_due", add_days(nowdate(), -2))

		found = [r for r in rows_of("Calibration Due") if r.get("asset") == asset.name]
		self.assertEqual(len(found), 1, "expired apparatus in use must be listed")
		self.assertEqual(found[0]["status"], "Expired")

	def test_an_asset_the_laboratory_never_used_is_not_its_problem(self):
		item = frappe.db.get_value("Item", {"is_fixed_asset": 1}, ["name", "asset_category"], as_dict=True)
		if not item:
			self.skipTest("no fixed-asset Item to build a test Asset from")

		company = frappe.db.get_default("company") or frappe.get_all("Company", limit=1)[0].name
		asset = frappe.get_doc({
			"doctype": "Asset", "asset_name": "Unused Company Vehicle",
			"item_code": item.name, "asset_category": item.asset_category, "company": company,
			"available_for_use_date": nowdate(), "purchase_date": nowdate(),
			"gross_purchase_amount": 500, "net_purchase_amount": 500,
		}).insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.set_value("Asset", asset.name, "custom_calibration_due", add_days(nowdate(), -2))

		names = [r.get("asset") for r in rows_of("Calibration Due")]
		self.assertNotIn(asset.name, names)

	# --------------------------------------------------------------- scope

	def test_every_report_names_the_roles_that_may_see_it(self):
		"""A Script Report with no roles is visible to everyone."""
		for name in (
			"Samples Awaiting Testing", "Overdue Laboratory Jobs",
			"Worksheets Awaiting Authorisation", "Laboratory Turnaround", "Calibration Due",
		):
			with self.subTest(report=name):
				roles = frappe.get_all("Has Role", filters={"parent": name, "parenttype": "Report"}, pluck="role")
				self.assertTrue(roles, f"{name} would otherwise be readable by anyone")
