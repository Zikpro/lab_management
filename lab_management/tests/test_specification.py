# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Limits live on a Specification the laboratory edits, not in code.

The point of the master is that Geotech replaces these numbers themselves.
These tests assert the two things that has to mean: the engine reads whatever
is on the record, and an unconfirmed limit never reaches a client as a verdict.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from lab_management.tests.test_worksheet_flow import ensure_acv_method, ensure_customer, ensure_technician


class TestSpecification(FrappeTestCase):
	def setUp(self):
		self.customer = ensure_customer()
		self.method = ensure_acv_method()
		self.technician = ensure_technician()

	def tearDown(self):
		frappe.db.rollback()

	def make_spec(self, maximum, status="Confirmed", name="Test Spec"):
		if frappe.db.exists("Specification", name):
			frappe.delete_doc("Specification", name, force=True, ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Specification", "specification_name": name, "status": status,
			"limits": [{
				"test_method": self.method, "output_code": "acv_avg", "operator": "<=",
				"max_value": maximum, "source": "test fixture",
				"remark_on_pass": "Comply", "remark_on_fail": "Does not comply",
			}],
		})
		return doc.insert(ignore_permissions=True)

	def make_worksheet(self, spec):
		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": self.customer,
			"date_received": nowdate(), "specification": spec.name,
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "spec fixture", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		})
		doc.insert()
		# average ACV lands on 29.45
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 1
		doc.save()
		return doc

	def test_the_limit_that_applies_is_the_one_on_the_record(self):
		"""Change the number on the master, the verdict changes with it."""
		lenient = self.make_spec(maximum=35, name="Lenient Spec")
		doc = self.make_worksheet(lenient)
		self.assertEqual(doc.overall_verdict, "Comply")

		strict = self.make_spec(maximum=25, name="Strict Spec")
		other = self.make_worksheet(strict)
		self.assertEqual(other.overall_verdict, "Does not comply",
						 "the same result judged against a tighter limit must fail")

	def test_a_specification_overrides_the_methods_own_limits(self):
		"""The job's specification is the more specific answer."""
		spec = self.make_spec(maximum=25, name="Overriding Spec")
		doc = self.make_worksheet(spec)
		# the ACV fixture method itself allows <= 30, which would have passed
		self.assertEqual(doc.overall_verdict, "Does not comply")

	def test_a_provisional_limit_prints_with_a_caveat_by_default(self):
		"""The result is useful, and the certificate says the limit is not
		confirmed rather than implying the laboratory vouched for it."""
		settings = frappe.get_single("Laboratory Settings")
		settings.provisional_verdict_action = "Print with caveat"
		settings.save(ignore_permissions=True)

		spec = self.make_spec(maximum=25, status="Provisional", name="Unconfirmed Spec")
		doc = self.make_worksheet(spec)
		self.assertEqual(doc.overall_verdict, "Does not comply")
		self.assertTrue(doc.verdict_is_printable())
		self.assertTrue(doc.verdict_caveat(), "an unconfirmed limit must say so")

		doc.submit()
		doc.reload()
		html = frappe.get_print("Test Worksheet", doc.name, print_format="Test Certificate")
		self.assertIn("Does not comply", html)
		self.assertIn("not been confirmed", html)

	def test_a_laboratory_can_withhold_provisional_verdicts_entirely(self):
		"""Both stances are available; the laboratory chooses in Settings."""
		settings = frappe.get_single("Laboratory Settings")
		settings.provisional_verdict_action = "Do not print"
		settings.save(ignore_permissions=True)

		spec = self.make_spec(maximum=25, status="Provisional", name="Withheld Spec")
		doc = self.make_worksheet(spec)
		self.assertEqual(doc.overall_verdict, "Does not comply", "still measured internally")
		self.assertFalse(doc.verdict_is_printable())

		doc.submit()
		doc.reload()
		html = frappe.get_print("Test Worksheet", doc.name, print_format="Test Certificate")
		self.assertNotIn("Does not comply", html)

	def test_confirming_the_specification_lets_the_verdict_print(self):
		settings = frappe.get_single("Laboratory Settings")
		settings.provisional_verdict_action = "Do not print"
		settings.save(ignore_permissions=True)

		spec = self.make_spec(maximum=25, status="Provisional", name="Soon Confirmed Spec")
		doc = self.make_worksheet(spec)
		self.assertFalse(doc.verdict_is_printable())

		spec.status = "Confirmed"
		spec.save(ignore_permissions=True)

		doc.reload()
		self.assertTrue(doc.verdict_is_printable())
		self.assertFalse(doc.verdict_caveat(), "a confirmed limit needs no caveat")
		self.assertEqual(spec.confirmed_by, "Administrator", "who vouched for it is recorded")
		self.assertTrue(spec.confirmed_on)

	def test_a_worksheet_with_no_specification_falls_back_to_the_method(self):
		job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": self.customer, "date_received": nowdate(),
		}).insert(ignore_permissions=True)
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "no spec", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		})
		doc.insert()
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 1
		doc.save()

		self.assertEqual(doc.overall_verdict, "Comply", "the method's own <= 30 applies")
		self.assertTrue(doc.verdict_is_printable(), "the laboratory's own limits are its own")

	def test_a_limit_with_no_bound_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc({
				"doctype": "Specification", "specification_name": "Broken Spec", "status": "Provisional",
				"limits": [{"test_method": self.method, "output_code": "acv_avg", "operator": "<="}],
			}).insert(ignore_permissions=True)

	def test_the_seeded_starting_specification_is_provisional(self):
		"""Shipped values must never print as verdicts before Geotech confirms."""
		from lab_management.setup.specifications import PROVISIONAL_SPEC

		if not frappe.db.exists("Specification", PROVISIONAL_SPEC):
			self.skipTest("starting specification not seeded on this site")

		doc = frappe.get_doc("Specification", PROVISIONAL_SPEC)
		self.assertEqual(doc.status, "Provisional")
		self.assertTrue(doc.limits)
		for row in doc.limits:
			self.assertTrue(row.source, f"{row.output_code} must say where its limit came from")
