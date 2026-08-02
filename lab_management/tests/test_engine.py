# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The engine is checked against Geotech's own worksheets.

Their scope document sets the acceptance test itself: approved sample inputs
must reproduce the known spreadsheet output within the agreed rounding rule.
Every number asserted below was taken from a real Geotech workbook, so these
tests are simultaneously the regression suite and the client's acceptance
evidence.
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from lab_management.engine import (
	CalculationError,
	evaluate_method,
	h_interp_at,
	h_linreg_intercept,
	h_linreg_slope,
	h_peak_of_parabola,
	h_peak_value_of_parabola,
	h_pct_passing,
	h_weighted_sum,
)


def make_method(**kwargs):
	"""An unsaved Test Method, so the engine can be exercised without touching
	the database."""
	values = {
		"doctype": "Test Method",
		"test_name": "Engine Fixture",
		"standard": "n/a",
		"material_stream": "Aggregate",
		"shape": "Scalar",
		"inputs": [],
		"formulas": [],
		"acceptance": [],
	}
	values.update(kwargs)
	return frappe.get_doc(values)


class TestEngineHelpers(FrappeTestCase):
	def test_weighted_sum_matches_soundness_arithmetic(self):
		# Losses of 1%, 2% and 3% over fractions carrying 50%, 30% and 20%.
		self.assertAlmostEqual(h_weighted_sum([1, 2, 3], [50, 30, 20]), 1.7, places=6)

	def test_weighted_sum_rejects_mismatched_lengths(self):
		self.assertRaises(CalculationError, h_weighted_sum, [1, 2], [50])

	def test_pct_passing(self):
		self.assertEqual(h_pct_passing([0, 25, 50, 100], 100), [100.0, 75.0, 50.0, 0.0])

	def test_pct_passing_rejects_zero_total(self):
		self.assertRaises(CalculationError, h_pct_passing, [1], 0)

	def test_linreg_recovers_a_known_line(self):
		# y = 3x + 7
		xs, ys = [1, 2, 3, 4], [10, 13, 16, 19]
		self.assertAlmostEqual(h_linreg_slope(xs, ys), 3.0, places=9)
		self.assertAlmostEqual(h_linreg_intercept(xs, ys), 7.0, places=9)

	def test_parabola_peak_recovers_a_known_vertex(self):
		# y = -2(x-5)^2 + 30, peak at x=5, y=30
		xs = [3, 4, 5, 6, 7]
		ys = [-2 * (x - 5) ** 2 + 30 for x in xs]
		self.assertAlmostEqual(h_peak_of_parabola(xs, ys), 5.0, places=6)
		self.assertAlmostEqual(h_peak_value_of_parabola(xs, ys), 30.0, places=6)

	def test_interp_at_reads_between_points(self):
		self.assertAlmostEqual(h_interp_at([0, 2.5, 5.0], [0, 10, 18], 2.5), 10.0, places=9)
		self.assertAlmostEqual(h_interp_at([0, 2.0, 4.0], [0, 10, 20], 3.0), 15.0, places=9)

	def test_interp_at_clamps_outside_the_curve(self):
		self.assertEqual(h_interp_at([1, 2], [10, 20], 0), 10)
		self.assertEqual(h_interp_at([1, 2], [10, 20], 9), 20)


class TestEngineAgainstGeotechSheets(FrappeTestCase):
	def test_acv_reproduces_the_warsheikh_sheet(self):
		"""Aggregate Crushing Value, BS 812-110, Warsheikh workbook."""
		method = make_method(
			test_name="Aggregate Crushing Value",
			inputs=[
				{"input_code": "m1", "label": "Original specimen", "scope": "Per Specimen"},
				{"input_code": "m2", "label": "Passing 2.36mm", "scope": "Per Specimen"},
			],
			formulas=[
				{"output_code": "acv", "label": "ACV", "expression": "m2 / m1 * 100",
				 "scope": "Per Specimen", "precision_places": 2},
				{"output_code": "acv_avg", "label": "Average ACV", "expression": "avg(acv)",
				 "scope": "Per Test", "precision_places": 2},
			],
			acceptance=[
				{"output_code": "acv_avg", "operator": "<=", "max_value": 30,
				 "remark_on_pass": "Comply", "remark_on_fail": "Does not comply"}
			],
		)

		result = evaluate_method(
			method,
			{1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}},
		)

		self.assertEqual(result["per_specimen"][1]["acv"], 29.88)
		self.assertEqual(result["per_specimen"][2]["acv"], 29.02)
		self.assertEqual(result["per_test"]["acv_avg"], 29.45)

		verdict = result["verdicts"][0]
		self.assertTrue(verdict["passed"])
		self.assertEqual(verdict["remark"], "Comply")

	def test_sand_equivalent_reproduces_the_warsheikh_sheet(self):
		"""Sand Equivalent, AASHTO T176. Their sheet reports 61.40 / 66.67, average 64.04."""
		method = make_method(
			test_name="Sand Equivalent",
			inputs=[
				{"input_code": "clay", "label": "Clay reading", "scope": "Per Specimen"},
				{"input_code": "sand", "label": "Sand reading", "scope": "Per Specimen"},
			],
			formulas=[
				{"output_code": "se", "label": "Sand Equivalent", "expression": "sand / clay * 100",
				 "scope": "Per Specimen", "precision_places": 2},
				{"output_code": "se_avg", "label": "Average", "expression": "avg(se)",
				 "scope": "Per Test", "precision_places": 2},
			],
		)

		result = evaluate_method(
			method,
			{1: {"clay": 11.4, "sand": 7.0}, 2: {"clay": 12.0, "sand": 8.0}},
		)

		self.assertEqual(result["per_specimen"][1]["se"], 61.40)
		self.assertEqual(result["per_specimen"][2]["se"], 66.67)
		self.assertEqual(result["per_test"]["se_avg"], 64.04)

	def test_concrete_cube_reproduces_the_midnimo_tower_sheet(self):
		"""ASTM C39. Cube GEO-638: 150mm cube, 286.59 kN failure load."""
		method = make_method(
			test_name="Concrete Cube Compressive Strength",
			material_stream="Concrete",
			shape="Multi Specimen",
			inputs=[
				{"input_code": "side", "label": "Cube side", "scope": "Per Specimen"},
				{"input_code": "load", "label": "Failure load", "scope": "Per Specimen"},
				{"input_code": "mass", "label": "Mass", "scope": "Per Specimen"},
			],
			formulas=[
				{"output_code": "area", "label": "Area", "expression": "side * side",
				 "scope": "Per Specimen", "precision_places": 4},
				{"output_code": "volume", "label": "Volume", "expression": "side * side * side",
				 "scope": "Per Specimen", "precision_places": 6},
				{"output_code": "density", "label": "Density", "expression": "mass / volume",
				 "scope": "Per Specimen", "precision_places": 0},
				{"output_code": "strength", "label": "Strength", "expression": "load / area / 1000",
				 "scope": "Per Specimen", "precision_places": 2},
				{"output_code": "avg_strength", "label": "Average strength", "expression": "avg(strength)",
				 "scope": "Per Test", "precision_places": 2},
			],
		)

		result = evaluate_method(
			method,
			{
				1: {"side": 0.15, "load": 286.59, "mass": 7.1},
				2: {"side": 0.15, "load": 224.07, "mass": 7.04},
			},
		)

		# 286.59 kN over 0.0225 m2 is 12.74 MPa
		self.assertEqual(result["per_specimen"][1]["strength"], 12.74)
		self.assertEqual(result["per_specimen"][2]["strength"], 9.96)
		self.assertEqual(result["per_specimen"][1]["density"], 2104)
		self.assertEqual(result["per_test"]["avg_strength"], 11.35)

	def test_per_test_scope_sees_specimen_values_as_a_list(self):
		"""The mechanism the whole engine rests on."""
		method = make_method(
			inputs=[{"input_code": "x", "label": "x", "scope": "Per Specimen"}],
			formulas=[
				{"output_code": "total", "label": "Total", "expression": "sum(x)",
				 "scope": "Per Test", "precision_places": 1},
				{"output_code": "count", "label": "Count", "expression": "len(x)",
				 "scope": "Per Test", "precision_places": 0},
			],
		)
		result = evaluate_method(method, {1: {"x": 10}, 2: {"x": 20}, 3: {"x": 30}})
		self.assertEqual(result["per_test"]["total"], 60.0)
		self.assertEqual(result["per_test"]["count"], 3)

	def test_a_later_formula_can_use_an_earlier_one(self):
		method = make_method(
			inputs=[{"input_code": "a", "label": "a", "scope": "Per Specimen"}],
			formulas=[
				{"output_code": "double", "label": "Double", "expression": "a * 2",
				 "scope": "Per Specimen", "precision_places": 2},
				{"output_code": "quad", "label": "Quadruple", "expression": "double * 2",
				 "scope": "Per Specimen", "precision_places": 2},
			],
		)
		result = evaluate_method(method, {1: {"a": 5}})
		self.assertEqual(result["per_specimen"][1]["quad"], 20.0)

	def test_division_by_zero_is_reported_not_crashed(self):
		method = make_method(
			inputs=[
				{"input_code": "a", "label": "a", "scope": "Per Specimen"},
				{"input_code": "b", "label": "b", "scope": "Per Specimen"},
			],
			formulas=[{"output_code": "r", "label": "Ratio", "expression": "a / b",
					   "scope": "Per Specimen", "precision_places": 2}],
		)
		self.assertRaises(CalculationError, evaluate_method, method, {1: {"a": 1, "b": 0}})

	def test_a_failing_result_is_marked_not_complying(self):
		method = make_method(
			inputs=[{"input_code": "m1", "label": "m1", "scope": "Per Specimen"},
					{"input_code": "m2", "label": "m2", "scope": "Per Specimen"}],
			formulas=[
				{"output_code": "acv", "label": "ACV", "expression": "m2 / m1 * 100",
				 "scope": "Per Specimen", "precision_places": 2},
				{"output_code": "acv_avg", "label": "Average", "expression": "avg(acv)",
				 "scope": "Per Test", "precision_places": 2},
			],
			acceptance=[{"output_code": "acv_avg", "operator": "<=", "max_value": 30,
						 "remark_on_pass": "Comply", "remark_on_fail": "Does not comply"}],
		)
		# 40% crushing value is well outside the limit
		result = evaluate_method(method, {1: {"m1": 1000, "m2": 400}})
		self.assertFalse(result["verdicts"][0]["passed"])
		self.assertEqual(result["verdicts"][0]["remark"], "Does not comply")

	def test_the_evaluator_refuses_to_reach_outside_itself(self):
		"""Formulas are laboratory arithmetic, not a way into the system."""
		method = make_method(
			inputs=[{"input_code": "a", "label": "a", "scope": "Per Specimen"}],
			formulas=[{"output_code": "r", "label": "Escape", "expression": "__import__('os').getcwd()",
					   "scope": "Per Specimen"}],
		)
		self.assertRaises(Exception, evaluate_method, method, {1: {"a": 1}})
