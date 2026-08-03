# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""A starting specification, seeded Provisional.

These are values commonly written into road and concrete works specifications
for the tests Geotech already runs. They are a starting point so the
laboratory is not typing a blank table, and every one of them carries the
basis it came from.

They are NOT Geotech's limits until Geotech says so. The specification ships
with status Provisional. A provisional verdict is printed with a caveat
naming the limits as unconfirmed -- or withheld entirely, whichever the
laboratory chooses in Laboratory Settings. What it never does is print as
though the limit were confirmed. The laboratory replaces the numbers with the
ones its contracts actually specify and sets the status to Confirmed, and the
caveat stops appearing.

The limits that genuinely vary most between specifications are marked as such
in their basis text, because a number that looks authoritative is more
dangerous than an obviously blank one.
"""

import frappe

PROVISIONAL_SPEC = "Provisional — General Road Works"

#: (test_name, output_code, operator, min, max, basis)
LIMITS = [
	(
		"Aggregate Crushing Value", "acv_avg", "<=", None, 30,
		"Commonly specified for base course aggregate under BS 812-110. "
		"Wearing course is often tighter. Confirm against the contract.",
	),
	(
		"Aggregate Impact Value", "aiv_avg", "<=", None, 30,
		"Commonly specified for base course aggregate under BS 812-112. "
		"Confirm against the contract.",
	),
	(
		"Los Angeles Abrasion", "laa_mean", "<=", None, 40,
		"AASHTO T96. Widely specified between 30 and 50 depending on layer -- "
		"this varies a lot by specification and needs confirming.",
	),
	(
		"Specific Gravity and Water Absorption", "absorption_avg", "<=", None, 2,
		"Water absorption for concrete aggregate is commonly capped at 2 to 3 per cent. "
		"Confirm against the mix specification.",
	),
	(
		"Sodium Sulphate Soundness (Coarse Aggregate)", "total_loss", "<=", None, 12,
		"AASHTO T104, the figure usually quoted for coarse aggregate. Confirm.",
	),
	(
		"Sodium Sulphate Soundness (Fine Aggregate)", "total_loss", "<=", None, 15,
		"AASHTO T104, the figure usually quoted for fine aggregate. Confirm.",
	),
	(
		"Sand Equivalent", "se_avg", ">=", 45, None,
		"AASHTO T176. Specified anywhere from 35 to 50 depending on the layer "
		"and authority -- this varies a lot and needs confirming.",
	),
	(
		"Bitumen Affinity", "coating_avg", ">=", 95, None,
		"Taken from Geotech's own Bitumen Affinity worksheet, which states "
		"a requirement of >95 per cent. This one came from the client.",
	),
]


def seed_provisional_specification():
	"""Create the starting specification once, and never touch it again.

	Guarded on the record existing rather than on each limit: once the
	laboratory has edited these numbers they are the laboratory's, and a
	later migrate must not quietly put a suggested value back.
	"""
	if frappe.db.exists("Specification", PROVISIONAL_SPEC):
		adopt_as_default(PROVISIONAL_SPEC)
		return

	doc = frappe.new_doc("Specification")
	doc.specification_name = PROVISIONAL_SPEC
	doc.standard = "Starting values — replace with the governing specification"
	doc.status = "Provisional"
	doc.notes = (
		"<p>These limits are a starting point, not Geotech's. Results are measured "
		"against them and shown against them in the laboratory, but <b>no certificate "
		"will print a pass or a fail while this specification is Provisional</b>.</p>"
		"<p>To put them to use: replace each limit with the figure the governing "
		"contract or authority actually specifies, record where it came from in the "
		"Basis column, then set the status to Confirmed.</p>"
		"<p>Different works usually need different specifications. Copy this record "
		"per contract or per layer rather than editing one shared set.</p>"
	)

	for test_name, output_code, operator, minimum, maximum, basis in LIMITS:
		method = frappe.db.get_value("Test Method", {"test_name": test_name, "docstatus": 1})
		if not method:
			continue
		doc.append("limits", {
			"test_method": method,
			"output_code": output_code,
			"operator": operator,
			"min_value": minimum,
			"max_value": maximum,
			"source": basis,
			"remark_on_pass": "Comply",
			"remark_on_fail": "Does not comply",
		})

	if not doc.limits:
		return

	doc.insert(ignore_permissions=True)
	adopt_as_default(doc.name)
	frappe.db.commit()
	return doc.name


def adopt_as_default(specification):
	"""Point the laboratory at a specification, if it has not chosen one.

	Runs whether or not this call created the record, because a site seeded
	before the default setting existed already has the specification and would
	otherwise never adopt it -- leaving every job measured against nothing.
	Only ever fills a blank: a laboratory that picked its own default keeps it.
	"""
	if frappe.db.get_single_value("Laboratory Settings", "default_specification"):
		return
	if frappe.db.exists("Specification", specification):
		frappe.db.set_single_value(
			"Laboratory Settings", "default_specification", specification
		)
