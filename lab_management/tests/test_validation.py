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


class TestDeskTile(FrappeTestCase):
	"""The app's own tile on the apps screen.

	Frappe writes a Desktop Icon once, when it first meets an app, and never
	revisits it -- so anything wrong at install time stays wrong forever unless
	the app reconciles it. sync_desktop_icon() runs on every migrate for
	exactly that reason, and these assert what it must reconcile.
	"""

	def test_the_tile_opens_in_this_window_not_a_new_tab(self):
		"""link_type must be Workspace Sidebar, never External.

		Left External -- which is how this app's tile was actually created --
		the apps screen renders an absolute URL with target="_blank", so
		clicking Lab Management opened a second tab onto the same desk and
		abandoned the first. Construction Management, whose tile says Workspace
		Sidebar, navigates in place. This app is workspace-backed too.
		"""
		from lab_management.setup.roles import sync_desktop_icon

		if not frappe.db.exists("Desktop Icon", "Lab Management"):
			self.skipTest("no desk tile on this site")

		# whatever state the site is in, including the broken one
		frappe.db.set_value("Desktop Icon", "Lab Management", "link_type", "External")
		sync_desktop_icon()

		self.assertEqual(
			frappe.db.get_value("Desktop Icon", "Lab Management", "link_type"),
			"Workspace Sidebar",
			"an External tile opens the desk in a second tab",
		)

	def test_the_tile_points_at_the_route_the_hook_declares(self):
		from lab_management.setup.roles import sync_desktop_icon

		if not frappe.db.exists("Desktop Icon", "Lab Management"):
			self.skipTest("no desk tile on this site")

		details = frappe.get_hooks("add_to_apps_screen", app_name="lab_management")[0]
		frappe.db.set_value("Desktop Icon", "Lab Management", "link", "/app/stale-route")
		sync_desktop_icon()

		self.assertEqual(
			frappe.db.get_value("Desktop Icon", "Lab Management", "link"),
			details.get("route"),
		)
