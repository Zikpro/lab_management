# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class LaboratorySample(Document):
	def validate(self):
		self.validate_geometry()

	def validate_geometry(self):
		"""Depths and diameters are physical quantities, not free numbers.

		A negative depth, or a borehole whose top is below its bottom, is not
		a judgement about the data -- it is impossible. A sample recorded that
		way cannot be located again afterwards, and where a sample came from
		is exactly what a disputed certificate turns on.
		"""
		for lower, upper, label in (
			("depth_from", "depth_to", _("Depth")),
			("core_depth_from", "core_depth_to", _("Core depth")),
		):
			start, end = flt(self.get(lower)), flt(self.get(upper))
			if start < 0 or end < 0:
				frappe.throw(_("{0} cannot be negative.").format(label))
			if end and start > end:
				frappe.throw(
					_("{0} starts at {1} m but ends at {2} m.").format(label, start, end)
				)

		if flt(self.core_diameter) < 0:
			frappe.throw(_("Core diameter cannot be negative."))
