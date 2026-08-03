# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Every seeded method, checked against Geotech's own workbooks.

The acceptance criterion they wrote is that approved sample inputs must
reproduce the known output within the agreed rounding rule. So each case here
carries the real readings from a real sheet and the number that sheet already
prints. If a formula is ever edited into something that no longer reproduces
the laboratory's own results, these fail.

Sources, all in the client's Lab Management folder:
    Aggregate Warsheikh.xlsx        ACV, AIV, LAA, SG, SSS coarse and fine,
                                    Sand Equivalent, Grading
    ROCK tests results1.xlsx        UCS, Point Load
    SOIL TEMPLATES/*.xlsx           Organic Content, Bulk Density, Specific
                                    Gravity, Permeability, Compaction, Shear
    CONCRETE TEMPLATE/*.xlsx        Cube crushing
"""

import frappe
from frappe.tests.utils import FrappeTestCase

from lab_management.engine import evaluate_method
from lab_management.setup.test_methods import ALL_METHODS, build

#: Each case: readings per specimen, whole-test readings, and the figures the
#: client's sheet prints for them.
CASES = {
	"Aggregate Crushing Value": {
		"specimens": {1: {"m1": 2307.5, "m3": 1618.0}, 2: {"m1": 2322.4, "m3": 1648.5}},
		"per_specimen": {1: {"acv": 29.88}, 2: {"acv": 29.02}},
		"per_test": {"acv_avg": 29.45},
	},
	"Aggregate Impact Value": {
		"specimens": {1: {"m1": 290.7, "m3": 214.1}, 2: {"m1": 291.6, "m3": 218.9}},
		"per_specimen": {1: {"aiv": 26.35}, 2: {"aiv": 24.93}},
		"per_test": {"aiv_avg": 25.64},
	},
	"Los Angeles Abrasion": {
		"specimens": {1: {"m1": 5000.0, "m2": 3434.0}, 2: {"m1": 5010.0, "m2": 3438.0}},
		"per_specimen": {1: {"laa": 31.32}, 2: {"laa": 31.38}},
		"per_test": {"laa_mean": 31.35},
	},
	"Specific Gravity and Water Absorption": {
		"specimens": {
			1: {"a": 606.3, "b": 629.8, "c": 288.0},
			2: {"a": 646.0, "b": 673.0, "c": 309.0},
		},
		"test": {"t": 28.5, "rw": 0.999042},
		"per_specimen": {
			1: {"sd": 1.774, "ss": 1.843, "sa": 1.905, "rd": 1.772, "absorption": 3.88},
			2: {"sd": 1.775, "ss": 1.849, "sa": 1.917, "rd": 1.773, "absorption": 4.18},
		},
	},
	"Sodium Sulphate Soundness (Coarse Aggregate)": {
		"specimens": {
			1: {"a": 747.3, "b": 747.3},
			2: {"a": 1555.2, "b": 1555.2},
			3: {"a": 579.4, "b": 579.4},
			4: {"a": 42.3, "b": 42.3},
			5: {"a": 9.8, "b": 9.2},
		},
		"per_specimen": {
			1: {"d": 25.47}, 2: {"d": 53.01}, 3: {"d": 19.75},
			4: {"d": 1.44}, 5: {"d": 0.33, "c": 6.12},
		},
		"per_test": {"total_loss": 0.02},
	},
	"Sodium Sulphate Soundness (Fine Aggregate)": {
		"specimens": {
			1: {"a": 49.4, "b": 48.3},
			2: {"a": 240.6, "b": 240.0},
			3: {"a": 82.6, "b": 82.6},
			4: {"a": 43.4, "b": 39.1},
		},
		"per_specimen": {
			1: {"d": 11.88, "c": 2.23}, 2: {"d": 57.84, "c": 0.25},
			3: {"d": 19.86}, 4: {"d": 10.43, "c": 9.91},
		},
		"per_test": {"total_loss": 1.44},
	},
	"Sand Equivalent": {
		"specimens": {1: {"a": 11.4, "b": 7.0}, 2: {"a": 12.0, "b": 8.0}},
		"per_specimen": {1: {"se": 61.40}, 2: {"se": 66.67}},
		# Their sheet reports 64.04 -- the average of the unrounded specimen
		# values. Averaging the rounded ones would give 64.03.
		"per_test": {"se_avg": 64.04},
	},
	"Bitumen Affinity": {
		"specimens": {1: {"coating": 98.0}, 2: {"coating": 98.0}},
		"per_test": {"coating_avg": 98.0},
		"verdict": "Comply",
	},
	"Unconfined Compressive Strength": {
		"specimens": {
			1: {"d": 70.0, "h": 140.0, "ucs": 3.1},
			2: {"d": 90.0, "h": 180.0, "ucs": 4.2},
			3: {"d": 82.0, "h": 140.0, "ucs": 3.7},
			4: {"d": 70.0, "h": 171.0, "ucs": 2.2},
		},
		"per_specimen": {
			1: {"area": 3848.45, "ratio": 2.0, "cf": 1.0, "ucs_corrected": 3.10},
			2: {"area": 6361.73, "ratio": 2.0, "cf": 1.0, "ucs_corrected": 4.20},
			3: {"area": 5281.02, "ratio": 1.707, "cf": 0.9678, "ucs_corrected": 3.58},
			4: {"ratio": 2.443, "cf": 1.0487, "ucs_corrected": 2.31},
		},
	},
	"Point Load Index": {
		"specimens": {
			1: {"de": 90.0, "p": 0.01},
			2: {"de": 70.0, "p": 0.07},
			3: {"de": 93.0, "p": 0.15},
			4: {"de": 89.0, "p": 0.30},
		},
		"test": {"cf": 1.3},
		"per_specimen": {
			1: {"is_uncorrected": 0.0012, "is50": 0.0016},
			2: {"is_uncorrected": 0.0143, "is50": 0.0186},
			3: {"is_uncorrected": 0.0173, "is50": 0.0225},
			4: {"is_uncorrected": 0.0379, "is50": 0.0492},
		},
	},
	"Organic Content": {
		"specimens": {
			1: {"mc": 40.0, "m3": 125.0, "m4": 124.05},
			2: {"mc": 35.7, "m3": 110.0, "m4": 109.4},
		},
		"per_specimen": {1: {"organic": 1.12}, 2: {"organic": 0.81}},
		"per_test": {"organic_avg": 0.96},
	},
	"Dry Soil Bulk Density": {
		"specimens": {
			1: {"w1": 135.0, "w2": 263.2, "w4": 95.07},
			2: {"w1": 135.0, "w2": 262.8, "w4": 95.07},
		},
		"per_specimen": {1: {"w3": 128.2, "bd": 1.348}, 2: {"w3": 127.8, "bd": 1.344}},
		"per_test": {"bd_avg": 1.346},
	},
	"Specific Gravity of Soil": {
		"specimens": {
			1: {"w1": 606.0, "w2": 706.0, "w3": 1623.6, "w4": 1563.0},
			2: {"w1": 606.0, "w2": 706.0, "w3": 1624.1, "w4": 1563.0},
		},
		"test": {"k": 0.999466},
		"per_specimen": {1: {"gs": 2.537}, 2: {"gs": 2.569}},
		"per_test": {"gs_avg": 2.553},
	},
	"Falling Head Permeability": {
		"specimens": {
			1: {"t": 4.0, "h1": 140.0, "h2": 130.0, "rt": 0.845},
			2: {"t": 4.0, "h1": 135.0, "h2": 125.0, "rt": 0.845},
			3: {"t": 4.0, "h1": 125.0, "h2": 115.0, "rt": 0.845},
			4: {"t": 4.0, "h1": 120.0, "h2": 110.0, "rt": 0.845},
		},
		"test": {"length": 6.18, "area": 30.0, "a_pipe": 0.78},
		"per_specimen": {
			1: {"k": 0.00251550}, 2: {"k": 0.00261234},
			3: {"k": 0.00283028}, 4: {"k": 0.00295348},
		},
		"per_test": {"k_avg": 0.00272790},
	},
	"Direct Shear": {
		"specimens": {
			1: {"normal_stress": 50.0, "gauge": 22.0},
			2: {"normal_stress": 100.0, "gauge": 48.5},
			3: {"normal_stress": 200.0, "gauge": 91.0},
		},
		"test": {"ring_factor": 0.004481, "shear_area": 0.003},
		"per_specimen": {
			1: {"shear_stress": 32.86}, 2: {"shear_stress": 72.44}, 3: {"shear_stress": 135.92},
		},
		"per_test": {"cohesion": 1.12},
	},
	# TP1(0.0-1.5m).xlsx "CBR", proving ring 0.05528 kN/division.
	# Their sheet leaves the 5 mm reading blank on the 30- and 65-blow moulds,
	# so only the 10-blow mould exercises both penetrations.
	"California Bearing Ratio": {
		"specimens": {
			1: {"blows": 10, "g_2_5": 18.4, "g_5_0": 38.2},
			2: {"blows": 30, "g_2_5": 54.0},
			3: {"blows": 65, "g_2_5": 65.2},
		},
		"test": {"ring_factor": 0.05528},
		"per_specimen": {
			1: {"cbr_2_5": 7.71, "cbr_5_0": 10.56, "cbr": 10.6},
			2: {"cbr_2_5": 22.61},
			3: {"cbr_2_5": 27.30},
		},
	},
	# BH1(0.0-4.5m)1.xlsx "PI. (2)" -- the four liquid-limit determinations.
	"Atterberg Limits": {
		"specimens": {
			1: {"penetration": 16.0, "wet_tin": 22.4, "dry_tin": 20.26, "tin": 10.1},
			2: {"penetration": 17.6, "wet_tin": 22.8, "dry_tin": 20.5, "tin": 10.1},
			3: {"penetration": 20.4, "wet_tin": 21.1, "dry_tin": 18.45, "tin": 7.1},
			4: {"penetration": 21.8, "wet_tin": 32.2, "dry_tin": 27.8, "tin": 9.6},
		},
		"test": {"l0": 140.0, "ld": 139.5},
		"per_specimen": {
			1: {"mc": 21.06}, 2: {"mc": 22.12}, 3: {"mc": 23.35}, 4: {"mc": 24.18},
		},
		# Their sheet reads 23.22 by fitting penetration on moisture and
		# inverting; this fits moisture on penetration and reads it at 20 mm,
		# which is the way the standard describes it. They agree to 2 dp.
		"per_test": {"ll": 23.2, "ls": 0.36},
	},
	"Concrete Cube Compressive Strength": {
		"specimens": {
			1: {"side": 0.15, "mass": 7.29, "load": 835.22},
			2: {"side": 0.15, "mass": 8.10, "load": 1008.21},
			3: {"side": 0.15, "mass": 8.04, "load": 941.26},
			4: {"side": 0.15, "mass": 7.92, "load": 881.22},
		},
		"per_specimen": {
			1: {"density": 2160.0, "strength": 37.12},
			2: {"density": 2400.0, "strength": 44.81},
			3: {"density": 2382.2, "strength": 41.83},
			4: {"density": 2346.7, "strength": 39.17},
		},
		"per_test": {"strength_avg": 40.73},
	},
}


class TestMethodOracle(FrappeTestCase):
	"""Each seeded method reproduces the client's own spreadsheet."""

	def method_for(self, test_name):
		for spec, stream in ALL_METHODS:
			if spec["test_name"] == test_name:
				return build(spec, stream)
		self.fail(f"{test_name} is not seeded")

	def test_every_case_reproduces_the_clients_spreadsheet(self):
		for test_name, case in CASES.items():
			with self.subTest(method=test_name):
				# Evaluated the way a worksheet does. Some of these sheets
				# genuinely leave a reading untaken -- two CBR moulds have no
				# 5 mm reading -- and the engine must decline to compute from
				# a measurement nobody made rather than treat it as zero.
				result = evaluate_method(
					self.method_for(test_name),
					case["specimens"],
					case.get("test", {}),
					skip_incomplete=True,
				)
				for index, expected in case.get("per_specimen", {}).items():
					for code, value in expected.items():
						self.assertAlmostEqual(
							result["per_specimen"][index][code], value, places=3,
							msg=f"{test_name} specimen {index} {code}",
						)
				for code, value in case.get("per_test", {}).items():
					self.assertAlmostEqual(
						result["per_test"][code], value, places=3,
						msg=f"{test_name} {code}",
					)
				if case.get("verdict"):
					self.assertEqual(result["verdicts"][0]["remark"], case["verdict"])
					self.assertTrue(result["verdicts"][0]["passed"])

	def test_compaction_finds_the_curve_the_client_reads_off_a_chart(self):
		"""Their sheet types the trendline coefficients in by hand.

		Fitting the parabola from the five points reproduces their optimum
		moisture to three decimals and their maximum dry density to under a
		kilogram per cubic metre -- without the transcription step.
		"""
		method = self.method_for(
			"Compaction (Maximum Dry Density / Optimum Moisture Content)"
		)
		# tin and mould masses that reproduce the five (MC, dry density) points
		specimens = {
			1: {"wet_tin": 83.5, "dry_tin": 79.7, "tin": 16.6,
				"mould_soil": 5420.0, "mould": 3700.0, "mould_volume": 937.4},
			2: {"wet_tin": 95.0, "dry_tin": 88.8, "tin": 18.4,
				"mould_soil": 5480.0, "mould": 3700.0, "mould_volume": 937.4},
			3: {"wet_tin": 108.6, "dry_tin": 98.8, "tin": 17.6,
				"mould_soil": 5530.0, "mould": 3700.0, "mould_volume": 937.4},
			4: {"wet_tin": 98.2, "dry_tin": 87.5, "tin": 16.8,
				"mould_soil": 5550.0, "mould": 3700.0, "mould_volume": 937.4},
			5: {"wet_tin": 92.7, "dry_tin": 79.8, "tin": 6.2,
				"mould_soil": 5545.0, "mould": 3700.0, "mould_volume": 937.4},
		}
		result = evaluate_method(method, specimens, {})

		self.assertAlmostEqual(result["per_specimen"][1]["mc"], 6.02, places=2)
		self.assertAlmostEqual(result["per_specimen"][1]["dd"], 1730.6, places=1)
		self.assertAlmostEqual(result["per_specimen"][5]["dd"], 1674.7, places=1)

		self.assertAlmostEqual(result["per_test"]["omc"], 9.83, places=2)
		self.assertAlmostEqual(result["per_test"]["mdd"], 1747.0, delta=1.0)

	def test_a_sieve_series_gives_one_figure_per_sieve(self):
		"""Grading, from the Warsheikh trial pit sheet."""
		method = self.method_for("Particle Size Distribution (Aggregate)")
		partials = [0, 0, 0, 0, 0, 4.6, 15.4, 3.5, 3.3, 3.5, 5.7, 3.5, 2.6, 25.0,
					110.0, 584.6, 121.0, 128.1]
		specimens = {i + 1: {"partial": v} for i, v in enumerate(partials)}
		result = evaluate_method(method, specimens, {"original_mass": 1010.8})

		# the sheet's own percentage passing at 20 mm, 2.36 mm and 0.075 mm
		self.assertAlmostEqual(result["per_specimen"][6]["passing"], 99.54, places=2)
		self.assertAlmostEqual(result["per_specimen"][11]["passing"], 96.44, places=2)
		self.assertAlmostEqual(result["per_specimen"][17]["passing"], 12.67, places=2)
		# and the stack closes on the original mass
		self.assertAlmostEqual(result["per_specimen"][18]["cum"], 1010.8, places=1)

	def test_the_shear_friction_angle_comes_from_the_fitted_line(self):
		"""⚠ The one place a seeded method does NOT reproduce their sheet.

		Their sheet takes cohesion from a least-squares fit of all three
		normal stresses (INTERCEPT) but the friction angle from only the first
		and last points (ATAN of the endpoint gradient). Those are two
		different lines, and a Mohr-Coulomb envelope is one line -- c and phi
		are its intercept and its gradient.

		Reading both off the same fitted line gives 34.20 deg where their
		sheet prints 34.49 deg. That 0.29 deg is a difference of method, not
		of rounding, so it is recorded here rather than tuned away, and it
		needs Geotech's confirmation before the method is approved for use.
		"""
		method = self.method_for("Direct Shear")
		specimens = {
			1: {"normal_stress": 50.0, "gauge": 22.0},
			2: {"normal_stress": 100.0, "gauge": 48.5},
			3: {"normal_stress": 200.0, "gauge": 91.0},
		}
		result = evaluate_method(
			method, specimens, {"ring_factor": 0.004481, "shear_area": 0.003}
		)
		self.assertAlmostEqual(result["per_test"]["cohesion"], 1.12, places=2)

		# the fitted line, which is what this method reports
		self.assertAlmostEqual(result["per_test"]["phi"], 34.20, places=2)

		# and their endpoint figure, for the record
		endpoint = 34.4924385650024
		self.assertAlmostEqual(result["per_test"]["phi"] - endpoint, -0.29, places=2)


class TestMethodSeed(FrappeTestCase):
	def test_every_seeded_method_is_valid_and_approvable(self):
		"""The validator accepts all of them: codes unique, every name in every
		formula resolves, every acceptance rule names a reported output."""
		for spec, stream in ALL_METHODS:
			with self.subTest(method=spec["test_name"]):
				doc = build(spec, stream)
				doc.test_name = f"{spec['test_name']} (seed check)"
				doc.insert(ignore_permissions=True)
				doc.submit()
				self.assertEqual(doc.docstatus, 1)

	def test_seeding_never_overwrites_a_revision_the_laboratory_made(self):
		"""The formulas ship as a starting library, not as managed content.

		Written to hold on a site that already has the library as well as on
		an empty one, because that is the situation every deployment after
		the first is in.
		"""
		from lab_management.setup.test_methods import seed_test_methods

		seed_test_methods()
		name = frappe.db.get_value("Test Method", {"test_name": "Sand Equivalent"})
		self.assertTrue(name)

		# the laboratory manager revises a formula
		frappe.db.set_value("Test Method Formula", {"parent": name, "output_code": "se"},
							"expression", "b / a * 99")

		self.assertEqual(seed_test_methods(), [])
		self.assertEqual(
			frappe.db.get_value("Test Method Formula",
								{"parent": name, "output_code": "se"}, "expression"),
			"b / a * 99",
		)

	def test_a_method_the_site_is_missing_is_created(self):
		from lab_management.setup.test_methods import seed_test_methods

		name = frappe.db.get_value("Test Method", {"test_name": "Bitumen Affinity"})
		if name:
			doc = frappe.get_doc("Test Method", name)
			if doc.docstatus == 1:
				doc.cancel()
			frappe.delete_doc("Test Method", name, force=True, ignore_permissions=True)

		created = seed_test_methods()
		names = {frappe.db.get_value("Test Method", c, "test_name") for c in created}
		self.assertIn("Bitumen Affinity", names)

		# and it comes back approved, ready for a technician to use
		restored = frappe.db.get_value("Test Method", {"test_name": "Bitumen Affinity"},
									   ["docstatus", "is_active"], as_dict=True)
		self.assertEqual(restored.docstatus, 1)
		self.assertTrue(restored.is_active)

	def test_a_method_added_in_a_later_release_reaches_a_running_site(self):
		"""The gap that hid CBR and Atterberg from every existing site."""
		from lab_management.setup.roles import seed_methods_if_never_seeded

		seed_methods_if_never_seeded()
		ledger = frappe.db.get_single_value("Laboratory Settings", "seeded_methods")
		self.assertTrue(ledger, "the site records what it has been offered")

		import json as _json

		offered = set(_json.loads(ledger))
		# pretend a new method shipped: drop one name from the ledger and
		# remove the record, as a fresh release would look
		name = frappe.db.get_value("Test Method", {"test_name": "Sand Equivalent"})
		doc = frappe.get_doc("Test Method", name)
		if doc.docstatus == 1:
			doc.cancel()
		frappe.delete_doc("Test Method", name, force=True, ignore_permissions=True)
		offered.discard("Sand Equivalent")
		frappe.db.set_single_value(
			"Laboratory Settings", "seeded_methods", _json.dumps(sorted(offered))
		)

		seed_methods_if_never_seeded()
		self.assertTrue(
			frappe.db.exists("Test Method", {"test_name": "Sand Equivalent"}),
			"a method the site has not been offered before must arrive",
		)

	def test_a_retired_method_is_not_resurrected(self):
		"""Deleting a method is a decision, not an accident to repair."""
		from lab_management.setup.roles import seed_methods_if_never_seeded

		seed_methods_if_never_seeded()

		name = frappe.db.get_value("Test Method", {"test_name": "Bitumen Affinity"})
		doc = frappe.get_doc("Test Method", name)
		if doc.docstatus == 1:
			doc.cancel()
		frappe.delete_doc("Test Method", name, force=True, ignore_permissions=True)

		seed_methods_if_never_seeded()
		self.assertFalse(
			frappe.db.exists("Test Method", {"test_name": "Bitumen Affinity"}),
			"a retired method must stay retired",
		)
