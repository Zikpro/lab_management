# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The path a real sample takes: received, tested, calculated, authorised."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate


def ensure_customer(name="UNOPS"):
	if not frappe.db.exists("Customer", name):
		frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": name,
				"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
				"territory": frappe.db.get_value("Territory", {"is_group": 0}, "name"),
			}
		).insert(ignore_permissions=True)
	return name


def ensure_acv_method():
	"""The Aggregate Crushing Value method, approved, as a Lab Manager would leave it."""
	existing = frappe.db.get_value("Test Method", {"test_name": "ACV Flow Fixture", "docstatus": 1})
	if existing:
		return existing

	method = frappe.get_doc(
		{
			"doctype": "Test Method",
			"test_name": "ACV Flow Fixture",
			"standard": "BS 812-110 : 1990",
			"material_stream": "Aggregate",
			"shape": "Scalar",
			"specimen_count": 2,
			"inputs": [
				{"input_code": "m1", "label": "Mass of original test specimen", "unit": "g",
				 "scope": "Per Specimen", "reqd": 1},
				{"input_code": "m2", "label": "Mass passing 2.36 mm sieve", "unit": "g",
				 "scope": "Per Specimen", "reqd": 1},
			],
			"formulas": [
				{"output_code": "acv", "label": "Aggregate Crushing Value", "expression": "m2 / m1 * 100",
				 "scope": "Per Specimen", "unit": "%", "precision_places": 2, "is_reported": 1},
				{"output_code": "acv_avg", "label": "Average ACV", "expression": "avg(acv)",
				 "scope": "Per Test", "unit": "%", "precision_places": 2, "is_reported": 1},
			],
			"acceptance": [
				{"output_code": "acv_avg", "operator": "<=", "max_value": 30,
				 "spec_reference": "BS 812-110", "remark_on_pass": "Comply",
				 "remark_on_fail": "Does not comply"}
			],
		}
	).insert(ignore_permissions=True)
	method.submit()
	return method.name


class TestWorksheetFlow(FrappeTestCase):
	def setUp(self):
		self.customer = ensure_customer()
		self.method = ensure_acv_method()

		self.job = frappe.get_doc(
			{
				"doctype": "Laboratory Job",
				"customer": self.customer,
				"date_received": nowdate(),
				"site_location": "Warsheikh",
				"contractor": "Aglool Limited and Max&Partners Ltd",
			}
		).insert(ignore_permissions=True)

		self.sample = frappe.get_doc(
			{
				"doctype": "Laboratory Sample",
				"job": self.job.name,
				"material_stream": "Aggregate",
				"sample_description": "Crushed stone",
				"size_fraction": "14-10 mm",
				"date_sampled": add_days(nowdate(), -2),
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make_worksheet(self, **kwargs):
		values = {
			"doctype": "Test Worksheet",
			"sample": self.sample.name,
			"test_method": self.method,
			"technician": "Administrator",
			"date_tested": nowdate(),
		}
		values.update(kwargs)
		return frappe.get_doc(values)

	def fill(self, doc, values):
		"""values: {specimen_index: {code: value}} -- writes as the entry panel does"""
		for row in doc.readings:
			value = values.get(row.specimen_index, {}).get(row.input_code)
			row.value = value
			row.has_value = 0 if value is None else 1

	def test_readings_are_laid_out_from_the_method(self):
		doc = self.make_worksheet().insert()

		# two determinations across two specimens
		self.assertEqual(len(doc.readings), 4)
		self.assertEqual({r.specimen_index for r in doc.readings}, {1, 2})
		# and each row carries the wording the technician will read
		labels = {r.label for r in doc.readings}
		self.assertIn("Mass of original test specimen", labels)

	def test_the_method_is_snapshotted_onto_the_worksheet(self):
		doc = self.make_worksheet().insert()
		self.assertEqual(doc.method_name, "ACV Flow Fixture")
		self.assertEqual(doc.method_standard, "BS 812-110 : 1990")
		self.assertEqual(doc.method_version, self.method)
		self.assertTrue(doc.method_snapshot)

	def test_results_are_calculated_on_save(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()

		by_code = {(o.specimen_index, o.output_code): o.value for o in doc.outputs}
		self.assertEqual(by_code[(1, "acv")], 29.88)
		self.assertEqual(by_code[(2, "acv")], 29.02)
		self.assertEqual(by_code[(0, "acv_avg")], 29.45)
		self.assertEqual(doc.overall_verdict, "Comply")

	def test_a_soil_method_cannot_be_run_on_an_aggregate_sample(self):
		soil = frappe.get_doc(
			{
				"doctype": "Test Method",
				"test_name": "Soil Fixture",
				"standard": "n/a",
				"material_stream": "Soil",
				"shape": "Scalar",
				"inputs": [{"input_code": "a", "label": "a", "scope": "Per Specimen", "reqd": 1}],
				"formulas": [{"output_code": "b", "label": "b", "expression": "a * 2",
							  "scope": "Per Specimen", "precision_places": 2}],
			}
		).insert(ignore_permissions=True)
		soil.submit()

		doc = self.make_worksheet(test_method=soil.name)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_an_unapproved_method_cannot_be_used(self):
		draft = frappe.get_doc(
			{
				"doctype": "Test Method",
				"test_name": "Draft Fixture",
				"standard": "n/a",
				"material_stream": "Aggregate",
				"shape": "Scalar",
				"inputs": [{"input_code": "a", "label": "a", "scope": "Per Specimen", "reqd": 1}],
				"formulas": [{"output_code": "b", "label": "b", "expression": "a * 2",
							  "scope": "Per Specimen", "precision_places": 2}],
			}
		).insert(ignore_permissions=True)

		doc = self.make_worksheet(test_method=draft.name)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_a_worksheet_with_missing_readings_cannot_be_authorised(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5}})  # m2 left blank
		doc.save()
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_authorising_issues_a_numbered_certificate(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.submit()
		doc.reload()

		self.assertTrue(doc.certificate_no)
		self.assertEqual(doc.certificate_revision, 0)
		self.assertTrue(doc.issued_on)
		self.assertEqual(doc.authorised_by, "Administrator")

	def test_a_correction_issues_the_next_revision_not_a_new_certificate(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.submit()
		doc.reload()
		original_number = doc.certificate_no

		doc.cancel()
		amended = frappe.copy_doc(doc)
		# a corrected reading
		amended.amended_from = doc.name
		amended.docstatus = 0
		amended.insert()
		self.fill(amended, {1: {"m1": 2307.5, "m2": 700.0}, 2: {"m1": 2322.4, "m2": 673.9}})
		amended.save()
		amended.submit()
		amended.reload()

		self.assertEqual(amended.certificate_no, original_number)
		self.assertEqual(amended.certificate_revision, 1)

	# ------------------------------------------------- a reading nobody took
	#
	# The value column is a Float, and a Float column cannot hold null, so a
	# determination that was never performed is stored as 0.000000000 -- the
	# same bytes as a measured zero. Before has_value existed, a worksheet
	# saved blank and reopened the next day passed the completeness check and
	# issued a numbered certificate on readings nobody had taken.

	def test_a_worksheet_saved_blank_cannot_be_submitted_after_reloading(self):
		doc = self.make_worksheet()
		doc.insert()
		doc.save()
		name = doc.name
		frappe.db.commit()

		# the technician comes back to it later: values now read 0.0, not None
		reopened = frappe.get_doc("Test Worksheet", name)
		self.assertTrue(all(r.value == 0.0 for r in reopened.readings))

		with self.assertRaises(frappe.ValidationError):
			reopened.submit()

		# submit() sets docstatus in memory before it validates, so the refusal
		# has to be read from the database rather than from the object
		self.assertEqual(frappe.db.get_value("Test Worksheet", name, "docstatus"), 0)
		self.assertFalse(frappe.db.get_value("Test Worksheet", name, "certificate_no"))

	def test_an_untaken_reading_is_left_out_of_the_calculation(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {}})
		doc.save()
		doc.reload()

		# specimen 2 was never read, so it contributes no result and does not
		# drag the average down with a phantom zero
		per_specimen = {o.specimen_index for o in doc.outputs if o.specimen_index}
		self.assertEqual(per_specimen, {1})

	def test_a_genuine_zero_is_a_reading_and_not_a_blank(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 0.0}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.reload()

		row = next(r for r in doc.readings if r.specimen_index == 1 and r.input_code == "m2")
		self.assertTrue(row.has_value)
		# and it computes rather than being skipped
		acv = next(
			o.value for o in doc.outputs if o.specimen_index == 1 and o.output_code == "acv"
		)
		self.assertEqual(acv, 0.0)

	def test_readings_written_without_the_flag_are_still_honoured(self):
		"""Rows from the API, or from a site older than the flag."""
		doc = self.make_worksheet()
		doc.insert()
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 0
		doc.save()
		doc.reload()

		self.assertTrue(all(r.has_value for r in doc.readings))
		doc.submit()
		self.assertTrue(doc.certificate_no)
