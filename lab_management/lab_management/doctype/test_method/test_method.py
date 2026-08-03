# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

from lab_management.engine import validate_limit_row
from frappe.utils import cint, now_datetime

#: Which helper functions each calculation shape is allowed to use. Kept here so
#: a method author is told at approval time that a formula cannot work, rather
#: than a technician discovering it mid-test.
#: Always available, whatever the shape.
#: More decimal places than this reports noise as though it were measurement.
MAX_PRECISION = 9

COMMON_HELPERS = {"avg", "sqrt", "ln", "abs", "min", "max", "round", "sum", "len", "pi", "atan_degrees"}

SHAPE_HELPERS = {
	"Scalar": set(),
	"Hydrostatic": set(),
	"Fraction Weighted": {"weighted_sum"},
	"Sieve Series": {"cumulative", "pct_passing"},
	"Curve Fit": {
		"linreg_slope", "linreg_intercept",
		"peak_of_parabola", "peak_value_of_parabola", "interp_at",
	},
	"Multi Specimen": set(),
	"Multi Stage": {"stage", "swell", "interp_at"},
}


class TestMethod(Document):
	"""A test expressed as data. Everything a technician will be asked for, and
	everything that will be computed from it, lives on this record rather than
	in code -- so the laboratory manager owns the formulas, and adding the
	twenty-first test needs no release.
	"""

	def validate(self):
		self.validate_counts()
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
		helpers = COMMON_HELPERS | SHAPE_HELPERS.get(self.shape, set())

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

		for row in self.acceptance:
			validate_limit_row(row)

	def validate_counts(self):
		"""A method's own defaults, inherited by every worksheet run under it."""
		if self.specimen_count is not None and cint(self.specimen_count) < 1:
			frappe.throw(_("A test runs at least one specimen."))

		if self.rounding_precision is not None and not 0 <= cint(self.rounding_precision) <= MAX_PRECISION:
			frappe.throw(
				_("Rounding precision must be between 0 and {0} decimal places.").format(MAX_PRECISION)
			)

		for row in self.formulas:
			if row.precision_places is None:
				continue
			if not 0 <= cint(row.precision_places) <= MAX_PRECISION:
				frappe.throw(
					_("Row {0}: {1} decimal places is not a precision a result can be reported to.").format(
						row.idx, row.precision_places
					)
				)
