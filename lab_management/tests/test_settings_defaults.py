# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Laboratory Settings is a Singleton created once, at install. A DocField
`default` only applies when a record is FIRST created, so a site whose
Singleton predates a field -- or one where the row was lost some other way --
carries no value for it at all, and every later save throws MandatoryError or
ValidationError for a field nobody touched.

Found live: a migrate on a long-lived site left `default_specimen_count`,
`sample_naming_series` and `certificate_naming_series` with no row in
`tabSingles` at all, which failed every test and every save that went anywhere
near Laboratory Settings, however unrelated the change being tested.
`ensure_settings_defaults()` is the repair; this pins it so the next time a
field like this goes missing, a test catches it instead of a client's save
button.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from lab_management.setup.roles import ensure_settings_defaults


class TestSettingsDefaults(FrappeTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def _drop(self, *fields):
		for field in fields:
			frappe.db.sql(
				"delete from tabSingles where doctype=%s and field=%s",
				("Laboratory Settings", field),
			)
		frappe.clear_cache()

	def test_a_missing_row_is_backfilled_from_the_fields_own_declared_default(self):
		self._drop("default_specimen_count", "sample_naming_series", "certificate_naming_series")

		ensure_settings_defaults()

		self.assertEqual(frappe.db.get_single_value("Laboratory Settings", "default_specimen_count"), 2)
		self.assertEqual(
			frappe.db.get_single_value("Laboratory Settings", "sample_naming_series"), "GEO-.#####"
		)
		self.assertEqual(
			frappe.db.get_single_value("Laboratory Settings", "certificate_naming_series"),
			"CERT-.YYYY.-.####",
		)

	def test_a_genuine_zero_is_left_alone_not_treated_as_missing(self):
		frappe.db.set_single_value("Laboratory Settings", "default_rounding_precision", 0)

		ensure_settings_defaults()

		self.assertEqual(
			frappe.db.get_single_value("Laboratory Settings", "default_rounding_precision"), 0
		)

	def test_calibration_alert_days_has_no_default_and_is_never_backfilled(self):
		# It is deliberately left blank on purpose -- check_calibration() reads
		# blank as "use the 14-day default", and 0 is its own valid "alert
		# immediately" setting. Filling either in here would silently change a
		# laboratory's calibration behaviour on their next migrate.
		self._drop("calibration_alert_days")

		ensure_settings_defaults()

		present = frappe.db.sql(
			"select 1 from tabSingles where doctype=%s and field=%s",
			("Laboratory Settings", "calibration_alert_days"),
		)
		self.assertFalse(present, "calibration_alert_days should still have no row")
