# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

#: Which helper functions each calculation shape is allowed to use. Kept here so
#: a method author is told at approval time that a formula cannot work, rather
#: than a technician discovering it mid-test.
SHAPE_HELPERS = {
	"Scalar": {"avg", "sqrt", "ln", "abs", "min", "max", "round"},
	"Hydrostatic": {"avg", "sqrt", "ln", "abs", "min", "max", "round"},
	"Fraction Weighted": {"avg", "weighted_sum", "abs", "min", "max", "round"},
	"Sieve Series": {"avg", "cumulative", "pct_passing", "abs", "min", "max", "round"},
	"Curve Fit": {
		"avg", "linreg_slope", "linreg_intercept", "peak_of_parabola",
		"interp_at", "sqrt", "ln", "abs", "min", "max", "round",
	},
	"Multi Specimen": {"avg", "abs", "min", "max", "round"},
	"Multi Stage": {"avg", "stage", "swell", "interp_at", "abs", "min", "max", "round"},
}


class TestMethod(Document):
	"""A test expressed as data. Everything a technician will be asked for, and
	everything that will be computed from it, lives on this record rather than
	in code -- so the laboratory manager owns the formulas, and adding the
	twenty-first test needs no release.
	"""

	def validate(self):
		self.validate_codes_unique()
		self.validate_formula_references()
		self.validate_acceptance_targets()

	def on_submit(self):
		self.db_set("approved_by", frappe.session.user)
		self.db_set("approved_on", now_datetime())

	def validate_codes_unique(self):
		"""A duplicated code would make a formula silently ambiguous."""
		seen = {}
		for row in self.inputs:
			code = (row.input_code or "").strip()
			if code in seen:
				frappe.throw(
					_("Input code {0} is used twice, in rows {1} and {2}.").format(
						frappe.bold(code), seen[code], row.idx
					)
				)
			seen[code] = row.idx

		for row in self.formulas:
			code = (row.output_code or "").strip()
			if code in seen:
				frappe.throw(
					_("Output code {0} in row {1} is already used by an input or an earlier calculation.").format(
						frappe.bold(code), row.idx
					)
				)
			seen[code] = row.idx

	def validate_formula_references(self):
		"""Every name a formula uses must be an input, an earlier output, or a
		helper the chosen shape allows.
		"""
		import re

		allowed = {(row.input_code or "").strip() for row in self.inputs}
		helpers = SHAPE_HELPERS.get(self.shape, set())

		for row in self.formulas:
			names = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", row.expression or ""))
			unknown = names - allowed - helpers
			if unknown:
				frappe.throw(
					_("Calculation {0} refers to {1}, which is not an input, not an earlier result, and not a function available to a {2} test.").format(
						frappe.bold(row.output_code or row.idx),
						frappe.bold(", ".join(sorted(unknown))),
						frappe.bold(self.shape),
					)
				)
			allowed.add((row.output_code or "").strip())

	def validate_acceptance_targets(self):
		"""An acceptance limit against a non-existent output would never fire."""
		outputs = {(row.output_code or "").strip() for row in self.formulas}
		for row in self.acceptance:
			if (row.output_code or "").strip() not in outputs:
				frappe.throw(
					_("Acceptance limit in row {0} refers to {1}, which this method does not calculate.").format(
						row.idx, frappe.bold(row.output_code)
					)
				)

			if row.operator == "between" and row.min_value >= row.max_value:
				frappe.throw(
					_("Acceptance limit in row {0} has a minimum that is not below its maximum.").format(row.idx)
				)
