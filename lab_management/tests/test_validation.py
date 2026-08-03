# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Bounded quantities reject impossible values.

Not judgement about the data: a negative depth, a borehole ending above where
it starts, or a test running zero specimens are impossible, and a laboratory
that stores them will certify from them.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from lab_management.tests.test_worksheet_flow import ensure_customer


class TestBoundedFields(FrappeTestCase):
	def setUp(self):
		self.customer = ensure_customer()
		self.job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": self.customer, "date_received": nowdate(),
		}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.db.rollback()

	def sample(self, **kwargs):
		values = {
			"doctype": "Laboratory Sample", "job": self.job.name, "material_stream": "Soil",
			"sample_description": "bounds fixture", "date_sampled": nowdate(),
		}
		values.update(kwargs)
		return frappe.get_doc(values)

	def test_a_negative_depth_is_rejected(self):
		self.assertRaises(frappe.ValidationError, self.sample(depth_from=-2).insert)

	def test_a_borehole_cannot_end_above_where_it_starts(self):
		with self.assertRaises(frappe.ValidationError) as ctx:
			self.sample(depth_from=6.0, depth_to=1.5).insert()
		self.assertIn("ends", str(ctx.exception).lower())

	def test_a_sensible_depth_range_saves(self):
		doc = self.sample(depth_from=1.5, depth_to=6.0).insert(ignore_permissions=True)
		self.assertEqual(doc.depth_to, 6.0)

	def test_a_negative_core_diameter_is_rejected(self):
		self.assertRaises(
			frappe.ValidationError,
			self.sample(material_stream="Rock", core_diameter=-70).insert,
		)

	def test_a_test_cannot_run_zero_specimens(self):
		settings = frappe.get_single("Laboratory Settings")
		settings.default_specimen_count = 0
		self.assertRaises(frappe.ValidationError, settings.save)

	def test_precision_beyond_measurement_is_rejected(self):
		settings = frappe.get_single("Laboratory Settings")
		settings.default_rounding_precision = 40
		self.assertRaises(frappe.ValidationError, settings.save)

	def test_negative_turnaround_days_are_rejected(self):
		settings = frappe.get_single("Laboratory Settings")
		settings.standard_turnaround_days = -3
		self.assertRaises(frappe.ValidationError, settings.save)


class TestCalibrationJobObservability(FrappeTestCase):
	"""A scheduled job that fails silently is the same as one that never ran."""

	def tearDown(self):
		frappe.db.rollback()

	def test_a_successful_run_is_stamped(self):
		from lab_management.tasks import check_calibration_expiry

		check_calibration_expiry()
		stamp = frappe.db.get_single_value("Laboratory Settings", "last_calibration_check")
		self.assertTrue(stamp, "silence must be distinguishable from success")
		self.assertIn("Ran", stamp)

	def test_a_failure_is_logged_and_stamped_not_swallowed(self):
		import lab_management.tasks as tasks

		original = tasks._check_calibration_expiry
		tasks._check_calibration_expiry = lambda: (_ for _ in ()).throw(RuntimeError("boom"))
		try:
			with self.assertRaises(RuntimeError):
				tasks.check_calibration_expiry()
		finally:
			tasks._check_calibration_expiry = original

		stamp = frappe.db.get_single_value("Laboratory Settings", "last_calibration_check")
		self.assertIn("Failed", stamp)
		self.assertTrue(
			frappe.db.exists("Error Log", {"error": ["like", "%boom%"]}),
			"the traceback must reach the error log, not just the worker",
		)
