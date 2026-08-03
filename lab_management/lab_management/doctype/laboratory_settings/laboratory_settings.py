# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

#: More decimal places than this reports noise as though it were measurement.
MAX_PRECISION = 9


class LaboratorySettings(Document):
	def validate(self):
		self.validate_counts()

	def validate_counts(self):
		"""These are the defaults every worksheet inherits, so a nonsense
		value here becomes a nonsense value on every test run afterwards."""
		if cint(self.default_specimen_count) < 1:
			frappe.throw(_("A test runs at least one specimen."))

		if not 0 <= cint(self.default_rounding_precision) <= MAX_PRECISION:
			frappe.throw(
				_("Rounding precision must be between 0 and {0} decimal places.").format(
					MAX_PRECISION
				)
			)

		for field, label in (
			("standard_turnaround_days", _("Standard turnaround")),
			("sample_retention_days", _("Sample retention")),
			("calibration_alert_days", _("Calibration alert")),
		):
			if cint(self.get(field)) < 0:
				frappe.throw(_("{0} cannot be a negative number of days.").format(label))
