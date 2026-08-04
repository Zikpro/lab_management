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
			"doctype": "Asset", "asset_type": "Existing Asset", "asset_name": "Report Test Sieve",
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

	def test_asking_what_is_out_of_calibration_now_does_not_answer_with_the_whole_horizon(self):
		"""within_days=0 means "already lapsed", not "no filter given".

		The default was applied with `or`, so a deliberate zero -- the question
		"which instruments must we stop using today" -- was indistinguishable
		from a blank box and answered with the full sixty-day list. That put
		instruments still comfortably in calibration in front of someone
		deciding what to take off the bench.
		"""
		item = frappe.db.get_value("Item", {"is_fixed_asset": 1}, ["name", "asset_category"], as_dict=True)
		if not item:
			self.skipTest("no fixed-asset Item to build a test Asset from")

		company = frappe.db.get_default("company") or frappe.get_all("Company", limit=1)[0].name
		asset = frappe.get_doc({
			"doctype": "Asset", "asset_type": "Existing Asset", "asset_name": "Report Test Balance",
			"item_code": item.name, "asset_category": item.asset_category, "company": company,
			"available_for_use_date": nowdate(), "purchase_date": nowdate(),
			"gross_purchase_amount": 500, "net_purchase_amount": 500,
		}).insert(ignore_permissions=True, ignore_mandatory=True)
		frappe.db.set_value("Asset", asset.name, "custom_calibration_due", add_days(nowdate(), 30))

		job = self.make_job()
		sample = self.make_sample(job)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		})
		doc.append("equipment", {"asset": asset.name})
		doc.insert()

		# due in thirty days: inside the default horizon, outside "right now"
		within_default = [r.get("asset") for r in rows_of("Calibration Due")]
		self.assertIn(asset.name, within_default)

		right_now = [r.get("asset") for r in rows_of("Calibration Due", {"within_days": 0})]
		self.assertNotIn(
			asset.name, right_now,
			"an instrument still in calibration must not be listed as out of it",
		)

	def test_an_asset_the_laboratory_never_used_is_not_its_problem(self):
		item = frappe.db.get_value("Item", {"is_fixed_asset": 1}, ["name", "asset_category"], as_dict=True)
		if not item:
			self.skipTest("no fixed-asset Item to build a test Asset from")

		company = frappe.db.get_default("company") or frappe.get_all("Company", limit=1)[0].name
		asset = frappe.get_doc({
			"doctype": "Asset", "asset_type": "Existing Asset", "asset_name": "Unused Company Vehicle",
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


class TestReportFilters(FrappeTestCase):
	"""Every report narrows by project and by date range.

	A filter that renders but does not narrow is worse than none: it invites
	someone to believe a list is scoped when it is not. So these assert the
	row count actually changes, not that the control exists.
	"""

	REPORTS = [
		"Samples Awaiting Testing", "Overdue Laboratory Jobs",
		"Worksheets Awaiting Authorisation", "Laboratory Turnaround",
		"Calibration Due", "Pass Fail by Test",
	]

	def setUp(self):
		self.customer = ensure_customer()
		self.method = ensure_acv_method()
		self.technician = ensure_technician()

	def tearDown(self):
		frappe.db.rollback()

	def make_project(self, name):
		if frappe.db.exists("Project", {"project_name": name}):
			return frappe.db.get_value("Project", {"project_name": name}, "name")
		return frappe.get_doc({"doctype": "Project", "project_name": name}).insert(
			ignore_permissions=True
		).name

	def test_every_report_offers_project_and_a_date_range(self):
		"""The filters are declared where the desk actually reads them."""
		import os

		import lab_management

		base = os.path.join(os.path.dirname(lab_management.__file__), "lab_management", "report")
		for name in self.REPORTS:
			with self.subTest(report=name):
				slug = name.lower().replace(" ", "_")
				path = os.path.join(base, slug, f"{slug}.js")
				self.assertTrue(os.path.exists(path), f"{name} has no filter script")
				script = open(path).read()
				for field in ("project", "from_date", "to_date"):
					self.assertIn(f'fieldname: "{field}"', script, f"{name} is missing {field}")

	def test_the_project_filter_actually_narrows(self):
		mine = self.make_project("Filter Project A")
		theirs = self.make_project("Filter Project B")

		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": self.customer,
			"date_received": nowdate(), "project": mine,
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "filter fixture", "date_sampled": nowdate(), "project": mine,
		}).insert(ignore_permissions=True)

		on_mine = [r["sample"] for r in rows_of("Samples Awaiting Testing", {"project": mine})]
		self.assertIn(sample.name, on_mine)

		on_theirs = [r["sample"] for r in rows_of("Samples Awaiting Testing", {"project": theirs})]
		self.assertNotIn(sample.name, on_theirs, "another project's samples must not appear")

	def test_the_date_range_actually_narrows(self):
		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": self.customer,
			"date_received": add_days(nowdate(), -20),
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "date fixture", "date_sampled": add_days(nowdate(), -20),
		}).insert(ignore_permissions=True)

		inside = [r["sample"] for r in rows_of(
			"Samples Awaiting Testing",
			{"from_date": add_days(nowdate(), -30), "to_date": nowdate()},
		)]
		self.assertIn(sample.name, inside)

		outside = [r["sample"] for r in rows_of(
			"Samples Awaiting Testing",
			{"from_date": add_days(nowdate(), -5), "to_date": nowdate()},
		)]
		self.assertNotIn(sample.name, outside, "a sample outside the window must drop out")

	def test_every_report_still_runs_with_all_filters_applied(self):
		"""Guards against a filter that only breaks when combined."""
		project = self.make_project("Filter Project A")
		combined = {
			"project": project,
			"from_date": add_days(nowdate(), -90),
			"to_date": nowdate(),
			"customer": self.customer,
		}
		for name in self.REPORTS:
			with self.subTest(report=name):
				rows_of(name, combined)


class TestReportAccess(FrappeTestCase):
	"""The roles a report names must actually be able to open it.

	Listing roles on a Report is not sufficient. Frappe also checks the
	report's ref_doctype, so a laboratory report anchored on an ERPNext
	doctype is refused to every laboratory role -- which is how Calibration
	Due, the report that protects certificate validity, was unopenable by the
	Lab Manager responsible for calibration.
	"""

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def user_with(self, role, email):
		if not frappe.db.exists("User", email):
			user = frappe.get_doc({
				"doctype": "User", "email": email, "first_name": role.replace(" ", ""),
				"last_name": "Probe", "send_welcome_email": 0,
			}).insert(ignore_permissions=True)
			user.append("roles", {"role": role})
			user.save(ignore_permissions=True)
		return email

	def test_each_report_opens_for_every_role_it_names(self):
		"""Every named role, not a sample of one.

		Checking only Lab Manager hid that a Lab Coordinator -- named on the
		turnaround and queue reports, and whose whole job is that queue --
		could not open them, because ref_doctype permission is checked too and
		they had none on Test Worksheet.
		"""
		for name in TestReportFilters.REPORTS:
			roles = frappe.get_all(
				"Has Role", filters={"parent": name, "parenttype": "Report"}, pluck="role"
			)
			self.assertTrue(roles, f"{name} names no roles")

			for role in roles:
				email = self.user_with(role, f"{role.lower().replace(' ', '.')}@example.com")
				with self.subTest(report=name, role=role):
					frappe.set_user(email)
					try:
						rows_of(name)
					except frappe.PermissionError as exc:
						self.fail(f"{role} is named on {name} but cannot open it: {exc}")
					finally:
						frappe.set_user("Administrator")

	def test_no_report_is_anchored_outside_this_app(self):
		"""ref_doctype gates access, so anchoring on another app's doctype
		silently hands the gate to that app's permissions."""
		ours = set(frappe.get_all(
			"DocType", filters={"module": "Lab Management"}, pluck="name"
		))
		for name in TestReportFilters.REPORTS:
			with self.subTest(report=name):
				ref = frappe.db.get_value("Report", name, "ref_doctype")
				self.assertIn(ref, ours, f"{name} is anchored on {ref}, outside Lab Management")


class TestPermissionMatrix(FrappeTestCase):
	"""Each role can reach what its job needs, and nothing beyond it.

	Read access is not a courtesy here: an Authorised Signatory who cannot
	open the Test Method is signing for a calculation they cannot inspect,
	and a Technical Reviewer who cannot open the sample cannot review.
	"""

	def perms(self, doctype, role):
		rows = frappe.get_all(
			"DocPerm", filters={"parent": doctype, "role": role},
			fields=["read", "write", "create", "submit"],
		)
		return rows[0] if rows else None

	def test_everyone_who_touches_a_worksheet_can_see_its_context(self):
		for role in ("Lab Technician", "Technical Reviewer", "Authorised Signatory", "Lab Coordinator"):
			for doctype in ("Laboratory Job", "Laboratory Sample", "Test Method"):
				with self.subTest(role=role, doctype=doctype):
					perm = self.perms(doctype, role)
					self.assertTrue(perm and perm.read, f"{role} cannot read {doctype}")

	def test_only_a_signatory_or_manager_may_authorise(self):
		"""Submit is what issues a certificate; it stays with two roles."""
		for role in ("Lab Technician", "Technical Reviewer", "Lab Coordinator"):
			with self.subTest(role=role):
				perm = self.perms("Test Worksheet", role)
				self.assertFalse(perm and perm.submit, f"{role} must not be able to authorise")

		for role in ("Authorised Signatory", "Lab Manager"):
			with self.subTest(role=role):
				self.assertTrue(self.perms("Test Worksheet", role).submit)

	def test_only_the_manager_owns_methods_and_settings(self):
		for role in ("Lab Technician", "Technical Reviewer", "Authorised Signatory", "Lab Coordinator"):
			with self.subTest(role=role):
				method = self.perms("Test Method", role)
				self.assertFalse(method.write, f"{role} must not edit test methods")
				self.assertIsNone(self.perms("Laboratory Settings", role),
								  f"{role} must not reach Laboratory Settings")
