# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The limits a job's results are judged against.

A test does not have one universal pass mark. The same Aggregate Crushing
Value is acceptable for a sub-base and not for a wearing course, so the limit
belongs to the specification governing the job, not to the test method. This
is that master: the laboratory writes it once and points jobs at it.

Limits ship Provisional. A provisional limit is calculated and shown, so the
laboratory can see how a result sits against it, but it is never printed as a
pass or a fail on a certificate. A limit nobody has checked is a guess, and a
guess that reaches a client as "Complies" is worse than no verdict at all --
it is the laboratory putting its name to something it did not verify.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime


class Specification(Document):
	def validate(self):
		self.validate_limits()
		self.stamp_confirmation()

	def validate_limits(self):
		for row in self.limits:
			if row.operator == "<=" and row.max_value is None:
				frappe.throw(_("Row {0}: a maximum is needed for a <= limit.").format(row.idx))
			if row.operator == ">=" and row.min_value is None:
				frappe.throw(_("Row {0}: a minimum is needed for a >= limit.").format(row.idx))
			if row.operator == "between" and (row.min_value is None or row.max_value is None):
				frappe.throw(_("Row {0}: a range needs both a minimum and a maximum.").format(row.idx))
			if (
				row.operator == "between"
				and row.min_value is not None
				and row.max_value is not None
				and row.min_value > row.max_value
			):
				frappe.throw(_("Row {0}: the minimum is above the maximum.").format(row.idx))

	def stamp_confirmation(self):
		"""Record who accepted these limits, because that is the person
		vouching for every verdict printed under them afterwards."""
		was = self.get_doc_before_save()
		previously = was.status if was else None

		if self.status == "Confirmed" and previously != "Confirmed":
			self.confirmed_by = frappe.session.user
			self.confirmed_on = now_datetime()
		elif self.status != "Confirmed":
			self.confirmed_by = None
			self.confirmed_on = None

	def acceptance_rules(self, test_method):
		"""The limits that apply to one test, shaped like Test Method
		Acceptance rows so the engine evaluates both the same way."""
		return [
			frappe._dict({
				"output_code": row.output_code,
				"operator": row.operator,
				"min_value": row.min_value,
				"max_value": row.max_value,
				"spec_reference": row.source or self.standard or self.name,
				"remark_on_pass": row.remark_on_pass or _("Comply"),
				"remark_on_fail": row.remark_on_fail or _("Does not comply"),
			})
			for row in self.limits
			if row.test_method == test_method
		]
