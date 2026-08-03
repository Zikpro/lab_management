# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The laboratory's test methods, as data.

Every formula here was read out of Geotech's own workbooks -- the sheets they
run the laboratory on today -- and each one is checked against the numbers
those sheets already produce (see tests/test_method_oracle.py). Their
spreadsheet is both the specification and the oracle.

These are seeded, not hardcoded. A Test Method is an ordinary submittable
record the laboratory manager owns: once seeded it is theirs to revise, and
re-running the seed will not touch a method that already exists. Adding the
twenty-third test needs no release.

Nothing here invents an acceptance limit. Where their sheet states a
requirement it is encoded; where it does not, the method calculates and
reports, and the limit is left for the specification that governs the job.
"""

import frappe

# --------------------------------------------------------------- aggregate

AGGREGATE = [
	{
		"test_name": "Aggregate Crushing Value",
		"standard": "BS 812-110 : 1990",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("m1", "Mass of original test specimen", "g", "Per Specimen", 1),
			("m3", "Mass of material retained on separating sieve", "g", "Per Specimen", 1),
		],
		"formulas": [
			# The technician weighs the whole specimen and the retained portion;
			# what passed the sieve is the difference, not a third weighing.
			("m2", "Mass of material passing separating sieve", "m1 - m3", "Per Specimen", "g", 1, 0),
			("acv", "Aggregate Crushing Value", "m2 / m1 * 100", "Per Specimen", "%", 2, 1),
			("acv_avg", "Average ACV", "avg(acv)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Aggregate Impact Value",
		"standard": "BS 812-112 : 1990",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("m1", "Weight of original sample", "g", "Per Specimen", 1),
			("m3", "Weight of material retained on 2.36 mm sieve", "g", "Per Specimen", 1),
		],
		"formulas": [
			("m2", "Weight of material passing 2.36 mm sieve", "m1 - m3", "Per Specimen", "g", 1, 0),
			("aiv", "Aggregate Impact Value", "m2 / m1 * 100", "Per Specimen", "%", 2, 1),
			("aiv_avg", "Average AIV", "avg(aiv)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Los Angeles Abrasion",
		"standard": "AASHTO T96 (ASTM C535)",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("m1", "Mass of sample before test", "g", "Per Specimen", 1),
			("m2", "Mass retained on 1.70 mm sieve", "g", "Per Specimen", 1),
		],
		"formulas": [
			("loss", "Mass passing 1.70 mm sieve", "m1 - m2", "Per Specimen", "g", 1, 0),
			("laa", "Los Angeles Abrasion value", "loss / m1 * 100", "Per Specimen", "%", 2, 1),
			("laa_mean", "Mean Los Angeles Abrasion value", "avg(laa)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Specific Gravity and Water Absorption",
		"standard": "AASHTO T85",
		"shape": "Hydrostatic",
		"specimen_count": 2,
		"inputs": [
			("a", "Mass of oven dry test sample in air", "g", "Per Specimen", 1),
			("b", "Mass of saturated surface dry test sample in air", "g", "Per Specimen", 1),
			("c", "Apparent mass of saturated test sample in water", "g", "Per Specimen", 1),
			("t", "Water temperature", "degC", "Per Test", 0),
			("rw", "Density of water at test temperature", "g/cm3", "Per Test", 1),
		],
		"formulas": [
			("sd", "Specific gravity, oven dry", "a / (b - c)", "Per Specimen", "", 3, 1),
			("ss", "Specific gravity, saturated surface dry", "b / (b - c)", "Per Specimen", "", 3, 1),
			("sa", "Apparent specific gravity", "a / (a - c)", "Per Specimen", "", 3, 1),
			("rd", "Density, oven dry", "rw * a / (b - c)", "Per Specimen", "g/cm3", 3, 1),
			# Their sheet computes this one from A on specimen 1 and from B on
			# specimen 2 -- a copy-paste slip. Density SSD is by definition
			# taken from the saturated surface dry mass.
			("rs", "Density, saturated surface dry", "rw * b / (b - c)", "Per Specimen", "g/cm3", 3, 1),
			("ra", "Apparent density", "rw * a / (a - c)", "Per Specimen", "g/cm3", 3, 1),
			("absorption", "Water absorption", "100 * (b - a) / a", "Per Specimen", "%", 2, 1),
			("absorption_avg", "Average water absorption", "avg(absorption)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Sodium Sulphate Soundness (Coarse Aggregate)",
		"standard": "AASHTO T104",
		"shape": "Fraction Weighted",
		"specimen_count": 5,
		"inputs": [
			("a", "Mass before test", "g", "Per Specimen", 1),
			("b", "Mass after test", "g", "Per Specimen", 1),
		],
		"formulas": [
			# Declared before the per-fraction formulas so they can see it: the
			# grading share of each fraction is its mass over the whole sample.
			("total_a", "Total mass before test", "sum(a)", "Per Test", "g", 1, 0),
			("d", "Grading of original sample", "a / total_a * 100", "Per Specimen", "%", 2, 1),
			("c", "Loss for this fraction", "(a - b) / a * 100", "Per Specimen", "%", 2, 1),
			("k", "Weighted loss for this fraction", "c * d / 100", "Per Specimen", "%", 3, 1),
			("total_loss", "Total weighted loss", "sum(k)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Sodium Sulphate Soundness (Fine Aggregate)",
		"standard": "AASHTO T104",
		"shape": "Fraction Weighted",
		"specimen_count": 4,
		"inputs": [
			("a", "Mass before test", "g", "Per Specimen", 1),
			("b", "Mass after test", "g", "Per Specimen", 1),
		],
		"formulas": [
			("total_a", "Total mass before test", "sum(a)", "Per Test", "g", 1, 0),
			("d", "Grading of original sample", "a / total_a * 100", "Per Specimen", "%", 2, 1),
			("c", "Loss for this fraction", "(a - b) / a * 100", "Per Specimen", "%", 2, 1),
			("k", "Weighted loss for this fraction", "c * d / 100", "Per Specimen", "%", 3, 1),
			("total_loss", "Total weighted loss", "sum(k)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Sand Equivalent",
		"standard": "AASHTO T176",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("a", "Clay reading", "in", "Per Specimen", 1),
			("b", "Sand reading", "in", "Per Specimen", 1),
		],
		"formulas": [
			("se", "Sand equivalent", "b / a * 100", "Per Specimen", "%", 2, 1),
			# Averaging the unrounded specimen values is what their sheet does
			# and it is what the standard intends: 64.04, not 64.03.
			("se_avg", "Average sand equivalent", "avg(se)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Bitumen Affinity",
		"standard": "AASHTO T182",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("coating", "Degree of particle coating", "%", "Per Specimen", 1),
		],
		"formulas": [
			("coating_avg", "Average degree of particle coating", "avg(coating)", "Per Test", "%", 1, 1),
		],
		# The only numeric requirement stated anywhere in their workbooks.
		"acceptance": [
			("coating_avg", ">=", None, 95, "AASHTO T182", "Comply", "Does not comply"),
		],
	},
	{
		"test_name": "Particle Size Distribution (Aggregate)",
		"standard": "BS 1377-2 : 1990",
		"shape": "Sieve Series",
		"specimen_count": 18,
		"inputs": [
			("partial", "Partial mass retained", "g", "Per Specimen", 1),
			("original_mass", "Original dry mass", "g", "Per Test", 1),
		],
		"formulas": [
			# One figure per sieve, computed for the whole stack at once and
			# spread back across the sieves.
			("cum", "Cumulative mass retained", "cumulative(partial)", "Per Test", "g", 1, 1),
			("passing", "Percentage passing", "pct_passing(cumulative(partial), original_mass)",
			 "Per Test", "%", 2, 1),
		],
	},
]

# -------------------------------------------------------------------- rock

ROCK = [
	{
		"test_name": "Unconfined Compressive Strength",
		"standard": "ASTM D7012",
		"shape": "Multi Specimen",
		"specimen_count": 8,
		"inputs": [
			("d", "Diameter of the core", "mm", "Per Specimen", 1),
			("h", "Height of the core", "mm", "Per Specimen", 1),
			("ucs", "Compressive strength of core", "MPa", "Per Specimen", 1),
		],
		"formulas": [
			("area", "Area", "pi * d ** 2 / 4", "Per Specimen", "mm2", 2, 1),
			("load", "Crushing load", "ucs * area", "Per Specimen", "N", 1, 1),
			("ratio", "Ratio H/D", "h / d", "Per Specimen", "", 3, 1),
			("cf", "Correction factor", "0.11 * ratio + 0.78", "Per Specimen", "", 4, 1),
			("ucs_corrected", "Corrected compressive strength", "cf * ucs", "Per Specimen", "MPa", 2, 1),
			("ucs_avg", "Average corrected compressive strength", "avg(ucs_corrected)", "Per Test", "MPa", 2, 1),
		],
	},
	{
		"test_name": "Point Load Index",
		"standard": "ASTM D5731 / ISRM RTH 325-89",
		"shape": "Multi Specimen",
		"specimen_count": 8,
		"inputs": [
			("de", "Equivalent core diameter", "mm", "Per Specimen", 1),
			("p", "Load at failure", "kN", "Per Specimen", 1),
			("cf", "Size correction factor", "", "Per Test", 1),
		],
		"formulas": [
			("is_uncorrected", "Uncorrected point load strength", "p / de ** 2 * 1000",
			 "Per Specimen", "MPa", 4, 1),
			("is50", "Point load strength index", "is_uncorrected * cf", "Per Specimen", "MPa", 4, 1),
			("is50_avg", "Average point load strength index", "avg(is50)", "Per Test", "MPa", 4, 1),
		],
	},
]

# -------------------------------------------------------------------- soil

SOIL = [
	{
		"test_name": "Organic Content",
		"standard": "BS 1377-3 : 1990",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("mc", "Crucible mass", "g", "Per Specimen", 1),
			("m3", "Crucible mass + dry soil", "g", "Per Specimen", 1),
			("m4", "Crucible mass + dry soil after ignition", "g", "Per Specimen", 1),
		],
		"formulas": [
			("organic", "Organic content", "(m3 - m4) / (m3 - mc) * 100", "Per Specimen", "%", 2, 1),
			("organic_avg", "Average organic content", "avg(organic)", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Dry Soil Bulk Density",
		"standard": "BS EN ISO 11272 : 2014",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("w1", "Mass of empty cylinder", "g", "Per Specimen", 1),
			("w2", "Mass of cylinder + dry soil", "g", "Per Specimen", 1),
			("w4", "Cylinder volume", "cm3", "Per Specimen", 1),
		],
		"formulas": [
			("w3", "Mass of dry soil", "w2 - w1", "Per Specimen", "g", 1, 1),
			("bd", "Bulk dry density of soil", "w3 / w4", "Per Specimen", "g/cm3", 3, 1),
			("bd_avg", "Average bulk density of soil", "avg(bd)", "Per Test", "g/cm3", 3, 1),
		],
	},
	{
		"test_name": "Specific Gravity of Soil",
		"standard": "BS 1377-2 : 1990",
		"shape": "Scalar",
		"specimen_count": 2,
		"inputs": [
			("w1", "Mass of empty bottle", "g", "Per Specimen", 1),
			("w2", "Mass of bottle + dry soil", "g", "Per Specimen", 1),
			("w3", "Mass of bottle + soil + water", "g", "Per Specimen", 1),
			("w4", "Mass of bottle + water only", "g", "Per Specimen", 1),
			("k", "Temperature coefficient", "", "Per Test", 1),
		],
		"formulas": [
			("gs", "Specific gravity of soil", "(w2 - w1) / ((w4 - w1) - (w3 - w2)) * k",
			 "Per Specimen", "", 3, 1),
			("gs_avg", "Average specific gravity of soil", "avg(gs)", "Per Test", "", 3, 1),
		],
	},
	{
		"test_name": "Falling Head Permeability",
		"standard": "BS 1377-5 : 1990",
		"shape": "Multi Specimen",
		"specimen_count": 4,
		"inputs": [
			("t", "Elapsed time", "s", "Per Specimen", 1),
			("h1", "Initial head", "cm", "Per Specimen", 1),
			("h2", "Final head", "cm", "Per Specimen", 1),
			("rt", "Temperature correction factor", "", "Per Specimen", 1),
			("length", "Length of specimen", "cm", "Per Test", 1),
			("area", "Cross-sectional area of the specimen", "cm2", "Per Test", 1),
			("a_pipe", "Cross-sectional area of the standpipe", "cm2", "Per Test", 1),
		],
		"formulas": [
			("k", "Coefficient of permeability", "a_pipe * length / (area * t) * ln(h1 / h2) * rt",
			 "Per Specimen", "cm/s", 8, 1),
			("k_avg", "Average coefficient of permeability", "avg(k)", "Per Test", "cm/s", 8, 1),
		],
	},
	{
		"test_name": "Compaction (Maximum Dry Density / Optimum Moisture Content)",
		"standard": "AASHTO T180",
		"shape": "Curve Fit",
		"specimen_count": 5,
		"inputs": [
			("wet_tin", "Weight of wet soil + tin", "g", "Per Specimen", 1),
			("dry_tin", "Weight of dry soil + tin", "g", "Per Specimen", 1),
			("tin", "Weight of tin", "g", "Per Specimen", 1),
			("mould_soil", "Mass of mould + soil", "g", "Per Specimen", 1),
			("mould", "Mass of mould", "g", "Per Specimen", 1),
			("mould_volume", "Volume of mould", "cm3", "Per Specimen", 1),
		],
		"formulas": [
			("water", "Weight of water", "wet_tin - dry_tin", "Per Specimen", "g", 2, 0),
			("dry_soil", "Weight of dry soil", "dry_tin - tin", "Per Specimen", "g", 2, 0),
			("mc", "Moisture content", "water / dry_soil * 100", "Per Specimen", "%", 2, 1),
			("compacted", "Mass of compacted soil", "mould_soil - mould", "Per Specimen", "g", 1, 0),
			("bulk", "Bulk density", "compacted / mould_volume * 1000", "Per Specimen", "kg/m3", 1, 1),
			("dd", "Dry density", "bulk / (1 + mc / 100)", "Per Specimen", "kg/m3", 1, 1),
			# Their sheet reads these two off a chart trendline and types the
			# coefficients in by hand. Fitting the curve directly removes that
			# transcription step and the rounding it carries.
			("omc", "Optimum moisture content", "peak_of_parabola(mc, dd)", "Per Test", "%", 2, 1),
			("mdd", "Maximum dry density", "peak_value_of_parabola(mc, dd)", "Per Test", "kg/m3", 1, 1),
		],
	},
	{
		"test_name": "Direct Shear",
		"standard": "ASTM D3080 / BS 1377-7 : 1990",
		# A Mohr-Coulomb envelope is a fitted line, and both cohesion and the
		# friction angle must be read off the same one.
		"shape": "Curve Fit",
		"specimen_count": 3,
		"inputs": [
			("normal_stress", "Normal stress", "kPa", "Per Specimen", 1),
			("gauge", "Peak gauge reading", "division", "Per Specimen", 1),
			("ring_factor", "Ring factor", "kN/division", "Per Test", 1),
			("shear_area", "Horizontal area of specimen", "m2", "Per Test", 1),
		],
		"formulas": [
			("shear_force", "Shear force", "gauge * ring_factor", "Per Specimen", "kN", 6, 0),
			("shear_stress", "Shear stress", "shear_force / shear_area", "Per Specimen", "kPa", 2, 1),
			("cohesion", "Cohesion", "linreg_intercept(normal_stress, shear_stress)", "Per Test", "kPa", 2, 1),
			# Their sheet takes the friction angle from the first and last
			# points while taking cohesion from a least-squares fit of all
			# three. Both come from the same fitted line here.
			("phi", "Angle of friction", "atan_degrees(linreg_slope(normal_stress, shear_stress))",
			 "Per Test", "deg", 2, 1),
		],
	},
	{
		"test_name": "California Bearing Ratio",
		"standard": "AASHTO T193 / BS 1377-4",
		"shape": "Multi Stage",
		"specimen_count": 3,
		"inputs": [
			("blows", "Number of blows", "", "Per Specimen", 1),
			("g_2_5", "Gauge reading at 2.5 mm", "division", "Per Specimen", 1),
			("g_5_0", "Gauge reading at 5.0 mm", "division", "Per Specimen", 0),
			("ring_factor", "Proving ring factor", "kN/division", "Per Test", 1),
		],
		"formulas": [
			("f_2_5", "Force on plunger at 2.5 mm", "g_2_5 * ring_factor", "Per Specimen", "kN", 4, 1),
			("f_5_0", "Force on plunger at 5.0 mm", "g_5_0 * ring_factor", "Per Specimen", "kN", 4, 1),
			# The standard loads a well-graded crushed stone carries at those
			# two penetrations; CBR is this soil as a percentage of that.
			("cbr_2_5", "CBR at 2.5 mm", "f_2_5 * 100 / 13.2", "Per Specimen", "%", 2, 1),
			("cbr_5_0", "CBR at 5.0 mm", "f_5_0 * 100 / 20", "Per Specimen", "%", 2, 1),
			# The standard takes the higher of the two, not the 2.5 mm value:
			# a 5 mm figure that comes out higher means the 2.5 mm reading
			# understated the soil.
			("cbr", "CBR", "max(cbr_2_5, cbr_5_0)", "Per Specimen", "%", 1, 1),
		],
	},
	{
		"test_name": "Atterberg Limits",
		"standard": "BS 1377-2 : 1990 / AASHTO T89, T90",
		"shape": "Curve Fit",
		"specimen_count": 4,
		"inputs": [
			("penetration", "Cone penetration", "mm", "Per Specimen", 1),
			("wet_tin", "Wet soil + tin", "g", "Per Specimen", 1),
			("dry_tin", "Dry soil + tin", "g", "Per Specimen", 1),
			("tin", "Mass of tin", "g", "Per Specimen", 1),
			("plastic_limit", "Plastic limit, measured", "%", "Per Test", 0),
			("l0", "Initial length of bar", "mm", "Per Test", 0),
			("ld", "Oven-dried length of bar", "mm", "Per Test", 0),
		],
		"formulas": [
			("mc", "Moisture content", "(wet_tin - dry_tin) / (dry_tin - tin) * 100",
			 "Per Specimen", "%", 2, 1),
			# Liquid limit is the moisture content at 20 mm penetration, read
			# off the fitted line rather than off a chart by eye.
			("ll", "Liquid limit",
			 "linreg_intercept(penetration, mc) + linreg_slope(penetration, mc) * 20",
			 "Per Test", "%", 1, 1),
			("pi", "Plasticity index", "ll - plastic_limit", "Per Test", "%", 1, 1),
			("ls", "Linear shrinkage", "(l0 - ld) / l0 * 100", "Per Test", "%", 2, 1),
		],
	},
	{
		"test_name": "Particle Size Distribution (Soil)",
		"standard": "BS 1377-2 : 1990",
		"shape": "Sieve Series",
		"specimen_count": 18,
		"inputs": [
			("partial", "Partial mass retained", "g", "Per Specimen", 1),
			("original_mass", "Original dry mass", "g", "Per Test", 1),
		],
		"formulas": [
			("cum", "Cumulative mass retained", "cumulative(partial)", "Per Test", "g", 1, 1),
			("passing", "Percentage passing", "pct_passing(cumulative(partial), original_mass)",
			 "Per Test", "%", 2, 1),
		],
	},
]

# ---------------------------------------------------------------- concrete

CONCRETE = [
	{
		"test_name": "Concrete Cube Compressive Strength",
		"standard": "ASTM C39",
		"shape": "Multi Specimen",
		"specimen_count": 4,
		"inputs": [
			("side", "Cube side", "m", "Per Specimen", 1),
			("mass", "Mass", "kg", "Per Specimen", 1),
			("load", "Failure load", "kN", "Per Specimen", 1),
			("required_strength", "Required strength at this age", "MPa", "Per Test", 0),
		],
		"formulas": [
			("area", "Area", "side ** 2", "Per Specimen", "m2", 4, 1),
			("volume", "Volume", "side ** 3", "Per Specimen", "m3", 6, 0),
			("density", "Density", "mass / volume", "Per Specimen", "kg/m3", 1, 1),
			("strength", "Compressive strength", "load / area / 1000", "Per Specimen", "MPa", 2, 1),
			("strength_avg", "Average compressive strength", "avg(strength)", "Per Test", "MPa", 2, 1),
		],
	},
]

ALL_METHODS = [
	(m, stream)
	for stream, group in (
		("Aggregate", AGGREGATE),
		("Rock", ROCK),
		("Soil", SOIL),
		("Concrete", CONCRETE),
	)
	for m in group
]


def build(spec, stream):
	"""Turn one entry above into a Test Method document."""
	doc = frappe.new_doc("Test Method")
	doc.test_name = spec["test_name"]
	doc.standard = spec["standard"]
	doc.material_stream = stream
	doc.shape = spec["shape"]
	doc.specimen_count = spec["specimen_count"]
	doc.is_active = 1

	for code, label, unit, scope, reqd in spec["inputs"]:
		doc.append("inputs", {
			"input_code": code, "label": label, "unit": unit, "scope": scope, "reqd": reqd,
		})

	for code, label, expression, scope, unit, places, reported in spec["formulas"]:
		doc.append("formulas", {
			"output_code": code, "label": label, "expression": expression, "scope": scope,
			"unit": unit, "precision_places": places, "is_reported": reported,
		})

	for code, operator, max_value, min_value, ref, on_pass, on_fail in spec.get("acceptance", []):
		doc.append("acceptance", {
			"output_code": code, "operator": operator,
			"max_value": max_value, "min_value": min_value,
			"spec_reference": ref, "remark_on_pass": on_pass, "remark_on_fail": on_fail,
		})

	return doc


def seed_test_methods():
	"""Create any method that is not on the site yet, and approve it.

	Never touches a method that already exists. Once seeded, the record
	belongs to the laboratory manager -- a later migrate must not quietly
	revert a formula or a limit they changed deliberately.
	"""
	created = []
	for spec, stream in ALL_METHODS:
		if frappe.db.exists("Test Method", {"test_name": spec["test_name"]}):
			continue
		doc = build(spec, stream)
		doc.insert(ignore_permissions=True)
		doc.submit()
		created.append(doc.name)

	return created
