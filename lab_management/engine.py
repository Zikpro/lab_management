# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Evaluates a Test Method against a worksheet's readings.

Formulas are written by the laboratory manager on the Test Method record, in
terms of the input codes that method declares. They are evaluated here through
Frappe's restricted evaluator with a fixed library of helpers -- never with
Python's own eval, and never with access to the database or the filesystem.

Scope is what makes one engine serve every shape of test:

    Per Specimen   evaluated once for each specimen. The context holds that
                   specimen's readings, any per-test readings, and any earlier
                   per-specimen results for the same specimen.

    Per Test       evaluated once for the whole worksheet. A per-specimen code
                   resolves to the list of its values across specimens, which
                   is why ``avg(acv)`` reads naturally and why a sieve series or
                   a compaction curve needs no special case.
"""

import math

import frappe
from frappe import _


class CalculationError(frappe.ValidationError):
	pass


# ---------------------------------------------------------------- helpers


def _flat(values):
	"""Accept a bare number or a list, always hand back a list of numbers."""
	if values is None:
		return []
	if isinstance(values, (list, tuple)):
		return [float(v) for v in values if v is not None]
	return [float(values)]


def h_avg(values):
	"""Mean of a specimen set. The single most used helper in the laboratory."""
	nums = _flat(values)
	if not nums:
		return 0.0
	return sum(nums) / len(nums)


def h_weighted_sum(values, weights):
	"""Sum of values weighted by a percentage distribution.

	Soundness works this way: each sieve fraction loses a percentage, and each
	fraction carries a share of the original grading.
	"""
	vals, wts = _flat(values), _flat(weights)
	if len(vals) != len(wts):
		frappe.throw(
			_("weighted_sum needs the same number of values and weights, but was given {0} and {1}.").format(
				len(vals), len(wts)
			),
			exc=CalculationError,
		)
	return sum(v * w for v, w in zip(vals, wts)) / 100.0


def h_cumulative(values):
	"""Running totals down a sieve stack."""
	total, out = 0.0, []
	for v in _flat(values):
		total += v
		out.append(total)
	return out


def h_pct_passing(cumulative_retained, total_mass):
	"""Percentage passing each sieve, from cumulative mass retained."""
	total = float(total_mass or 0)
	if not total:
		frappe.throw(_("pct_passing was given a total mass of zero."), exc=CalculationError)
	return [100.0 - (c / total * 100.0) for c in _flat(cumulative_retained)]


def _linreg(xs, ys):
	x, y = _flat(xs), _flat(ys)
	if len(x) != len(y) or len(x) < 2:
		frappe.throw(
			_("A straight-line fit needs at least two matching pairs of readings."),
			exc=CalculationError,
		)
	n = len(x)
	mx, my = sum(x) / n, sum(y) / n
	denom = sum((xi - mx) ** 2 for xi in x)
	if denom == 0:
		frappe.throw(_("A straight-line fit needs readings at more than one value."), exc=CalculationError)
	slope = sum((xi - mx) * (yi - my) for xi, yi in zip(x, y)) / denom
	return slope, my - slope * mx


def h_linreg_slope(xs, ys):
	"""Gradient of the best-fit line. Direct shear takes the friction angle from this."""
	return _linreg(xs, ys)[0]


def h_linreg_intercept(xs, ys):
	"""Intercept of the best-fit line. Direct shear takes cohesion from this."""
	return _linreg(xs, ys)[1]


def _parabola(xs, ys):
	"""Least-squares quadratic through the points, returned as (a, b, c)."""
	x, y = _flat(xs), _flat(ys)
	if len(x) != len(y) or len(x) < 3:
		frappe.throw(
			_("A compaction curve needs at least three matching pairs of readings."),
			exc=CalculationError,
		)

	# Normal equations for y = ax^2 + bx + c, solved by Gaussian elimination.
	sums = [sum(xi ** p for xi in x) for p in range(5)]
	rhs = [
		sum(yi for yi in y),
		sum(xi * yi for xi, yi in zip(x, y)),
		sum(xi * xi * yi for xi, yi in zip(x, y)),
	]
	m = [
		[sums[2], sums[1], sums[0], rhs[0]],
		[sums[3], sums[2], sums[1], rhs[1]],
		[sums[4], sums[3], sums[2], rhs[2]],
	]
	# order the rows so the pivots are the largest available
	for col in range(3):
		pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
		if abs(m[pivot][col]) < 1e-12:
			frappe.throw(_("These readings do not describe a curve."), exc=CalculationError)
		m[col], m[pivot] = m[pivot], m[col]
		for r in range(3):
			if r == col:
				continue
			factor = m[r][col] / m[col][col]
			for c in range(col, 4):
				m[r][c] -= factor * m[col][c]

	a, b, c = (m[i][3] / m[i][i] for i in range(3))
	return a, b, c


def h_peak_of_parabola(xs, ys):
	"""Where the fitted curve turns over. Compaction reads optimum moisture here."""
	a, b, _c = _parabola(xs, ys)
	if a == 0:
		frappe.throw(_("These readings do not describe a curve with a peak."), exc=CalculationError)
	return -b / (2 * a)


def h_peak_value_of_parabola(xs, ys):
	"""The height of that turning point. Compaction reads maximum dry density here."""
	a, b, c = _parabola(xs, ys)
	if a == 0:
		frappe.throw(_("These readings do not describe a curve with a peak."), exc=CalculationError)
	x_peak = -b / (2 * a)
	return a * x_peak ** 2 + b * x_peak + c


def h_interp_at(xs, ys, target):
	"""Read a curve at a fixed point. CBR is quoted at 2.5 mm and 5.0 mm."""
	x, y = _flat(xs), _flat(ys)
	if len(x) != len(y) or len(x) < 2:
		frappe.throw(_("Reading a curve needs at least two matching pairs."), exc=CalculationError)

	pairs = sorted(zip(x, y))
	t = float(target)
	if t <= pairs[0][0]:
		return pairs[0][1]
	if t >= pairs[-1][0]:
		return pairs[-1][1]

	for (x0, y0), (x1, y1) in zip(pairs, pairs[1:]):
		if x0 <= t <= x1:
			if x1 == x0:
				return y0
			return y0 + (y1 - y0) * (t - x0) / (x1 - x0)
	return pairs[-1][1]


def h_sqrt(value):
	v = float(value)
	if v < 0:
		frappe.throw(_("Cannot take the square root of a negative reading."), exc=CalculationError)
	return math.sqrt(v)


def h_ln(value):
	v = float(value)
	if v <= 0:
		frappe.throw(_("Cannot take the logarithm of a reading that is zero or negative."), exc=CalculationError)
	return math.log(v)


def h_stage(values, index):
	"""Pick one stage out of a multi-stage test, counting from 1."""
	nums = _flat(values)
	i = int(index)
	if i < 1 or i > len(nums):
		frappe.throw(
			_("This test has {0} stages, so stage {1} does not exist.").format(len(nums), i),
			exc=CalculationError,
		)
	return nums[i - 1]


def h_swell(before, after, gauge_length):
	"""Percentage swell after soaking, as CBR reports it."""
	length = float(gauge_length or 0)
	if not length:
		frappe.throw(_("Swell needs a gauge length."), exc=CalculationError)
	return (float(after) - float(before)) / length * 100.0


def h_atan_degrees(value):
	"""Angle of a gradient, in degrees. Direct shear reports the friction angle."""
	return math.degrees(math.atan(float(value)))


HELPERS = {
	"pi": math.pi,
	"atan_degrees": h_atan_degrees,
	"avg": h_avg,
	"weighted_sum": h_weighted_sum,
	"cumulative": h_cumulative,
	"pct_passing": h_pct_passing,
	"linreg_slope": h_linreg_slope,
	"linreg_intercept": h_linreg_intercept,
	"peak_of_parabola": h_peak_of_parabola,
	"peak_value_of_parabola": h_peak_value_of_parabola,
	"interp_at": h_interp_at,
	"stage": h_stage,
	"swell": h_swell,
	"sqrt": h_sqrt,
	"ln": h_ln,
	"abs": abs,
	"min": min,
	"max": max,
	"round": round,
	"sum": lambda v: sum(_flat(v)),
	"len": lambda v: len(_flat(v)),
}


# ---------------------------------------------------------------- evaluation


def _evaluate(expression, context, label):
	try:
		return frappe.safe_eval(expression, dict(HELPERS), dict(context))
	except CalculationError:
		raise
	except ZeroDivisionError:
		frappe.throw(
			_("{0} divides by zero with these readings. Check the entries it depends on.").format(
				frappe.bold(label)
			),
			exc=CalculationError,
		)
	except Exception as exc:
		frappe.throw(
			_("{0} could not be calculated: {1}").format(frappe.bold(label), exc),
			exc=CalculationError,
		)


def _round(value, places):
	if value is None or places is None:
		return value
	try:
		return round(float(value), int(places))
	except (TypeError, ValueError):
		return value


def evaluate_method(method, specimen_readings, test_readings=None, default_precision=2,
					skip_incomplete=False, acceptance_rules=None):
	"""Run a Test Method over a worksheet's readings.

	``specimen_readings``  {specimen_index: {input_code: value}}
	``test_readings``      {input_code: value} for whole-test inputs
	``acceptance_rules``   judge against these instead of the method's own. The
	                       specification governing a job is more specific than
	                       the method: the same result passes for a sub-base
	                       and fails for a wearing course.
	``skip_incomplete``    leave out any calculation whose readings are not all
	                       present, instead of refusing. A technician fills a
	                       worksheet over the course of a test and must be able
	                       to save it half-done; completeness is demanded when
	                       the result is authorised, not while it is being
	                       written.
	"""
	test_readings = dict(test_readings or {})
	indexes = sorted(specimen_readings or {})

	# Full precision is carried through the calculation and rounded only for
	# reporting. Rounding an intermediate and then averaging it gives a
	# different answer from averaging first -- their Sand Equivalent sheet
	# reports 64.04, which is the average of the unrounded specimen values;
	# rounding each specimen first would report 64.03.
	raw_specimen = {i: {} for i in indexes}
	raw_test = {}
	per_specimen = {i: {} for i in indexes}
	per_test = {}

	for row in method.formulas:
		label = row.label or row.output_code
		# 0 is a legitimate precision -- density is reported as whole numbers --
		# so this must test for absence, not for falsiness.
		places = row.precision_places if row.precision_places is not None else default_precision

		if row.scope == "Per Specimen":
			for i in indexes:
				context = dict(test_readings)
				context.update(specimen_readings[i])
				context.update(raw_specimen[i])
				context.update(raw_test)
				try:
					value = _evaluate(row.expression, context, f"{label} (specimen {i})")
				except Exception:
					if skip_incomplete:
						continue
					raise
				raw_specimen[i][row.output_code] = value
				per_specimen[i][row.output_code] = _round(value, places)
		else:
			context = dict(test_readings)
			context.update(raw_test)
			# a per-specimen code seen from test scope is the set of its values
			codes = {c for i in indexes for c in raw_specimen[i]}
			for code in codes:
				context[code] = [raw_specimen[i].get(code) for i in indexes if raw_specimen[i].get(code) is not None]
			for code in {c for i in indexes for c in specimen_readings[i]}:
				context.setdefault(
					code, [specimen_readings[i].get(code) for i in indexes if specimen_readings[i].get(code) is not None]
				)
			try:
				value = _evaluate(row.expression, context, label)
			except Exception:
				if skip_incomplete:
					continue
				raise
			raw_test[row.output_code] = value

			# A sieve series computes the whole stack in one go -- cumulative
			# mass and percentage passing are lists, one figure per sieve, and
			# the sieve is the specimen axis. Spread such a result back across
			# the specimens so each sieve carries its own number, rather than
			# storing a list in a field that holds one.
			if isinstance(value, (list, tuple)) and len(value) == len(indexes):
				for i, item in zip(indexes, value):
					raw_specimen[i][row.output_code] = item
					per_specimen[i][row.output_code] = _round(item, places)
			else:
				per_test[row.output_code] = _round(value, places)

	return {
		"per_specimen": per_specimen,
		"per_test": per_test,
		"verdicts": evaluate_acceptance(
			method, per_specimen, per_test, rules=acceptance_rules
		),
	}


def validate_limit_row(row, label=None):
	"""Check one acceptance limit's grammar.

	Test Method Acceptance and Specification Limit are the same grammar
	expressed twice, and the engine treats them identically -- so the rules
	about which bound an operator needs belong here, beside the code that
	applies them, rather than being written differently on each parent. They
	had already drifted: a limit the laboratory could not save on a
	Specification saved without complaint on a Test Method.
	"""
	where = _("Row {0}").format(row.idx) if getattr(row, "idx", None) else (label or _("Limit"))

	if row.operator == "<=" and row.max_value is None:
		frappe.throw(_("{0}: a maximum is needed for a <= limit.").format(where))
	if row.operator == ">=" and row.min_value is None:
		frappe.throw(_("{0}: a minimum is needed for a >= limit.").format(where))
	if row.operator == "between":
		if row.min_value is None or row.max_value is None:
			frappe.throw(_("{0}: a range needs both a minimum and a maximum.").format(where))
		if row.min_value > row.max_value:
			frappe.throw(_("{0}: the minimum is above the maximum.").format(where))


def evaluate_acceptance(method, per_specimen, per_test, rules=None):
	"""Compare reported results against the limits that govern them."""
	verdicts = []
	for rule in (rules if rules is not None else method.acceptance):
		value = per_test.get(rule.output_code)
		if value is None:
			for i in sorted(per_specimen):
				if rule.output_code in per_specimen[i]:
					value = per_specimen[i][rule.output_code]
					break
		if value is None:
			continue

		if rule.operator == "<=":
			passed = value <= rule.max_value
			limit = _("at most {0}").format(rule.max_value)
		elif rule.operator == ">=":
			passed = value >= rule.min_value
			limit = _("at least {0}").format(rule.min_value)
		else:
			passed = rule.min_value <= value <= rule.max_value
			limit = _("between {0} and {1}").format(rule.min_value, rule.max_value)

		verdicts.append(
			{
				"output_code": rule.output_code,
				"value": value,
				"limit": limit,
				"specification": rule.spec_reference,
				"passed": bool(passed),
				"remark": (rule.remark_on_pass if passed else rule.remark_on_fail),
			}
		)
	return verdicts
