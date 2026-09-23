# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

import json

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now_datetime, nowdate

from lab_management.engine import evaluate_method


class TestWorksheet(Document):
	"""One test on one sample.

	The technician records readings; the method's own formulas turn them into
	results. Calculation always happens here, on the server, so what is stored
	is never whatever a browser happened to send.
	"""

	#: Verdicts from the most recent calculate(), reused by the submit gate so
	#: it judges the same limits the certificate prints.
	_verdicts = None

	def validate(self):
		self.validate_not_already_amended()
		self.validate_specimen_count()
		self.snapshot_method()
		self.validate_method_matches_sample()
		self.prepare_readings()
		self.check_calibration()
		self.calculate()

	def before_submit(self):
		self.validate_not_self_authorised()
		self.validate_readings_complete()
		self.validate_acceptance()

	def on_submit(self):
		self.issue_certificate()
		self.post_internal_charge()

	def on_cancel(self):
		self.reverse_internal_charge()

	# ------------------------------------------------------------------ setup

	def validate_not_already_amended(self):
		"""Frappe names every amendment of a document `<name>-1` — it only
		increments when the thing being amended is itself an amendment. So
		amending the same cancelled worksheet a second time (reopen the
		original, not the amendment already made from it, and Amend again)
		asks for `<name>-1` twice and dies on a duplicate-entry error the
		user cannot make sense of. Catch it here and point at the amendment
		that already exists."""
		if not self.is_new() or not self.amended_from:
			return
		existing = frappe.db.get_value("Test Worksheet", {"amended_from": self.amended_from}, "name")
		if existing:
			frappe.throw(
				_("{0} was already amended as {1}. Open {1} instead of amending {0} again.").format(
					self.amended_from, existing
				),
				title=_("Already Amended"),
			)

	def validate_specimen_count(self):
		if self.specimen_count is not None and int(self.specimen_count) < 1:
			frappe.throw(_("A test runs at least one specimen."))

	def get_method(self):
		"""The method as it applies to this worksheet.

		Once submitted the snapshot governs, so revising a method never changes
		a result that has already been authorised.

		Held for the life of the document: validate() alone asks twice, and a
		submit asks four times, each one otherwise re-parsing the whole
		snapshot or re-reading five tables.
		"""
		key = (self.docstatus, self.test_method)
		if getattr(self, "_method_cache", None) and self._method_cache[0] == key:
			return self._method_cache[1]

		if self.docstatus == 1 and self.method_snapshot:
			method = frappe.get_doc(json.loads(self.method_snapshot))
		else:
			method = frappe.get_cached_doc("Test Method", self.test_method)

		self._method_cache = (key, method)
		return method

	def snapshot_method(self):
		"""Copy the method onto this worksheet the first time it is saved."""
		if self.method_snapshot or not self.test_method:
			return

		method = frappe.get_doc("Test Method", self.test_method)
		if method.docstatus != 1:
			frappe.throw(
				_("{0} has not been approved yet, so it cannot be used to test a sample.").format(
					frappe.bold(method.test_name)
				)
			)

		self.method_name = method.test_name
		self.method_standard = method.standard
		self.method_version = method.name
		if not self.specimen_count:
			self.specimen_count = method.specimen_count or self.settings().default_specimen_count or 2

		self.method_snapshot = json.dumps(method.as_dict(no_nulls=True), default=str)

	def settings(self):
		return frappe.get_cached_doc("Laboratory Settings")

	def validate_method_matches_sample(self):
		"""A soil method on an aggregate sample is a mistake, not a choice."""
		if not (self.sample and self.test_method):
			return

		sample_stream = frappe.db.get_value("Laboratory Sample", self.sample, "material_stream")
		method_stream = frappe.db.get_value("Test Method", self.test_method, "material_stream")
		if sample_stream and method_stream and sample_stream != method_stream:
			frappe.throw(
				_("{0} is a {1} test, but sample {2} is {3}.").format(
					frappe.bold(self.method_name or self.test_method),
					frappe.bold(method_stream),
					frappe.bold(self.sample),
					frappe.bold(sample_stream),
				)
			)

	def prepare_readings(self):
		"""Lay out one row per determination per specimen, labelled from the
		method, so a technician is never asked to type a bare code."""
		method = self.get_method()
		if not method.inputs:
			return

		count = max(1, int(self.specimen_count or 1))
		existing = {(r.specimen_index, r.input_code): r for r in self.readings}
		wanted = []

		for row in method.inputs:
			indexes = range(1, count + 1) if row.scope == "Per Specimen" else [0]
			for i in indexes:
				wanted.append((i, row.input_code, row.label, row.unit))

		rebuilt = []
		for index, code, label, unit in wanted:
			current = existing.get((index, code))
			rebuilt.append(
				{
					"specimen_index": index,
					"input_code": code,
					"label": label,
					"unit": unit,
					"value": current.value if current else None,
					"has_value": self.reading_taken(current),
				}
			)

		# Anything supplied that the method does not declare is being dropped
		# here. Say so. Typing cannot produce such a row -- the panel only draws
		# cells the method asked for -- but an import, an API call or a mapped
		# document can, and dropping it in silence is how a worksheet ends up
		# computing an average from half its specimens and looking finished.
		discarded = sorted(
			f"{code} (specimen {index})" if index else code
			for (index, code) in existing
			if (index, code) not in {(i, c) for i, c, _l, _u in wanted}
		)
		if discarded:
			frappe.msgprint(
				_("These readings are not part of {0} and were not kept: {1}").format(
					frappe.bold(method.test_name), ", ".join(discarded[:8])),
				title=_("Readings discarded"), indicator="orange")

		self.set("readings", rebuilt)

	@staticmethod
	def reading_taken(row):
		"""Whether a technician actually recorded this determination.

		The value column is a Float, and a Float column cannot be null -- an
		untaken reading is stored as 0.000000000, exactly like a measured zero.
		So the fact of entry is carried separately. Any non-zero number is
		treated as entered even when the flag is missing, which covers rows
		written through the API or by an older version of this app; the only
		case that needs the flag is a genuine measured zero, and a reading the
		flag does not vouch for is treated as not taken, which blocks a
		certificate rather than issuing one on numbers nobody measured.
		"""
		if not row:
			return 0
		# A value cleared in this session is not a reading, whatever the flag
		# says. The two can disagree after a document is copied or amended, and
		# the number is the thing being asserted, so it decides.
		if row.get("value") is None:
			return 0
		if row.get("has_value"):
			return 1
		return 1 if row.get("value") else 0

	# ------------------------------------------------------------- calculation

	def collect_readings(self):
		specimen, test = {}, {}
		for row in self.readings:
			if not self.reading_taken(row):
				continue
			if row.specimen_index:
				specimen.setdefault(row.specimen_index, {})[row.input_code] = row.value
			else:
				test[row.input_code] = row.value
		return specimen, test

	def governing_rules(self, method):
		"""The limits this worksheet is judged against.

		The specification on the job wins over the method's own acceptance
		rows. The same test is acceptable for a sub-base and not for a wearing
		course, so the job's specification is the more specific answer and the
		method's limits are only a fallback for a laboratory that has not set
		one up.
		"""
		if not self.specification:
			return method.acceptance

		spec = frappe.get_cached_doc("Specification", self.specification)
		rules = spec.acceptance_rules(self.test_method)
		return rules or method.acceptance

	def calculate(self):
		method = self.get_method()
		specimen, test = self.collect_readings()
		if not specimen and not test:
			self.set("outputs", [])
			self.overall_verdict = None
			self._verdicts = []
			return

		# A worksheet is filled in over the course of a test, so a draft must
		# calculate what it can and stay silent about the rest. Completeness is
		# demanded at authorisation, not while the technician is still working.
		result = evaluate_method(
			method,
			specimen or {1: {}},
			test,
			default_precision=self.settings().default_rounding_precision or 2,
			skip_incomplete=True,
			acceptance_rules=self.governing_rules(method),
		)

		labels = {r.output_code: (r.label, r.unit) for r in method.formulas}
		reported = {r.output_code for r in method.formulas if r.is_reported}
		verdicts = {v["output_code"]: v for v in result["verdicts"]}

		rows = []
		for index in sorted(result["per_specimen"]):
			for code, value in result["per_specimen"][index].items():
				if code not in reported:
					continue
				label, unit = labels.get(code, (code, None))
				rows.append({"specimen_index": index,
				             "specimen_display": str(index),
				             "output_code": code, "label": label,
							 "unit": unit, "value": value})

		for code, value in result["per_test"].items():
			if code not in reported:
				continue
			label, unit = labels.get(code, (code, None))
			# 0 is not a specimen -- it is the result for the whole test, and a
			# grid showing "0" invited exactly the wrong reading.
			rows.append({"specimen_index": 0,
			             "specimen_display": _("Whole test"),
			             "output_code": code, "label": label,
						 "unit": unit, "value": value,
						 "verdict": verdicts.get(code, {}).get("remark")})

		self.set("outputs", rows)
		self._verdicts = result["verdicts"]

		if result["verdicts"]:
			failed = [v for v in result["verdicts"] if not v["passed"]]
			self.overall_verdict = failed[0]["remark"] if failed else result["verdicts"][0]["remark"]
		else:
			self.overall_verdict = None

	# ---------------------------------------------------------------- controls

	def check_calibration(self):
		"""Apparatus out of calibration invalidates the result it produced."""
		action = self.settings().calibration_expiry_action or "Block"
		today = getdate(nowdate())

		# On a site where this app's migration has not run yet -- a restore
		# still catching up, or an install part way through -- the Asset
		# field this falls back to may not exist. frappe.db.get_value refuses
		# to query a field absent from the DocType's meta, which would
		# otherwise turn a missing column into a hard save failure on every
		# worksheet that names an apparatus, rather than the "not recorded"
		# it already handles just below.
		asset_has_field = frappe.get_meta("Asset").has_field("custom_calibration_due")

		for row in self.equipment:
			due = row.calibration_due
			if not due and asset_has_field:
				due = frappe.db.get_value("Asset", row.asset, "custom_calibration_due")
			if not due:
				row.calibration_status = "Not recorded"
				continue

			if getdate(due) < today:
				row.calibration_status = "Expired"
				message = _("Calibration for {0} lapsed on {1}.").format(
					frappe.bold(row.asset_name or row.asset), frappe.format(due, "Date")
				)
				if action == "Block":
					frappe.throw(message, title=_("Apparatus out of calibration"))
				frappe.msgprint(message, indicator="orange", alert=True)
			else:
				row.calibration_status = "Valid"

	def validate_not_self_authorised(self):
		"""The person who ran the test cannot be the person who signs it off.

		Role permissions already stop a Lab Technician submitting at all, so
		the ordinary case is safe. This closes the narrower one: an Authorised
		Signatory who also runs tests could otherwise author a worksheet and
		authorise their own work, which is the whole separation the five
		laboratory roles exist to create. A certificate signed by the person
		who performed the test is not independent, and that is what makes it
		contestable when the result is disputed.
		"""
		if self.technician != frappe.session.user:
			return

		message = _(
			"{0} ran this test, so cannot also authorise it. A certificate needs a "
			"second pair of eyes: have another Authorised Signatory issue it."
		).format(frappe.bold(frappe.db.get_value("User", self.technician, "full_name") or self.technician))

		if (self.settings().self_authorisation_action or "Block") == "Warn":
			frappe.msgprint(message, indicator="orange", alert=True)
			return

		frappe.throw(message, title=_("Cannot authorise your own work"))

	def validate_readings_complete(self):
		method = self.get_method()
		required = {r.input_code for r in method.inputs if r.reqd}
		missing = [
			f"{r.label or r.input_code}" + (f" (specimen {r.specimen_index})" if r.specimen_index else "")
			for r in self.readings
			if r.input_code in required and not self.reading_taken(r)
		]
		if missing:
			frappe.throw(
				_("These readings have not been recorded: {0}").format(", ".join(missing[:8])),
				title=_("Incomplete worksheet"),
			)

	def validate_acceptance(self):
		"""Refuse a certificate for a result outside its limits.

		Judged on the verdicts calculate() already produced on this same save,
		so the gate and the certificate are looking at the same limits. Judging
		afresh here re-ran every formula and, worse, did it without the job's
		specification -- so a result the certificate would have marked
		"Does not comply" could pass the gate that exists to stop it.
		"""
		if self.settings().failed_acceptance_action != "Block Certificate":
			return

		failed = [v for v in (self._verdicts or []) if not v["passed"]]
		if failed:
			frappe.throw(
				_("{0} is outside the limit of {1}. Laboratory Settings blocks a certificate in this case.").format(
					frappe.bold(failed[0]["output_code"]), failed[0]["limit"]
				),
				title=_("Result outside acceptance limits"),
			)

	def issue_certificate(self):
		"""Authorising a worksheet issues its certificate. Amending an
		authorised one issues the next revision rather than replacing it."""
		revision = 0
		number = None

		if self.amended_from:
			previous = frappe.db.get_value(
				"Test Worksheet", self.amended_from, ["certificate_no", "certificate_revision"], as_dict=True
			)
			if previous and previous.certificate_no:
				number = previous.certificate_no
				revision = (previous.certificate_revision or 0) + 1

		if not number:
			series = self.settings().certificate_naming_series or "CERT-.YYYY.-.####"
			number = frappe.model.naming.make_autoname(series)

		self.db_set("certificate_no", number)
		self.db_set("certificate_revision", revision)
		self.db_set("issued_on", now_datetime())
		self.db_set("authorised_by", frappe.session.user)

	# -------------------------------------------------------- internal charge

	def post_internal_charge(self):
		"""A test run for one of the company's own projects is a cost to that
		project, not revenue. Authorising it posts that cost.

		Only for internal jobs, and only when the laboratory has switched it on
		and named the accounts. Once switched on it fails loudly rather than
		skipping: someone who asked for their projects to carry laboratory cost
		would rather be told the rate is missing than find the cost silently
		absent at the end of the job.
		"""
		settings = self.settings()
		if not settings.post_internal_charges:
			return
		if not self.job:
			return
		job = frappe.db.get_value(
			"Laboratory Job", self.job, ["is_internal", "project"], as_dict=True
		)
		if not (job and job.is_internal):
			return

		project = job.project
		if not project:
			frappe.throw(
				_("This internal job has no Project, so its tests have nothing to be charged to."),
				title=_("Cannot post internal charge"),
			)

		for field, label in (
			("internal_expense_account", _("Laboratory Charge Account")),
			("internal_recovery_account", _("Internal Recovery Account")),
		):
			if not settings.get(field):
				frappe.throw(
					_("Set {0} in Laboratory Settings, or switch off Post Internal Charges.").format(
						frappe.bold(label)
					),
					title=_("Internal charging is not configured"),
				)

		rate = self.internal_charge_rate()
		if not rate:
			method = self.method_name or self.test_method
			frappe.throw(
				_("No rate found for {0}. Give its Test Method a Billing Item priced on {1}.").format(
					frappe.bold(method), frappe.bold(settings.internal_price_list or _("the internal price list"))
				),
				title=_("Cannot value this test"),
			)

		company = frappe.db.get_value("Project", project, "company") or frappe.defaults.get_user_default("Company")
		entry = frappe.get_doc({
			"doctype": "Journal Entry",
			"voucher_type": "Journal Entry",
			"company": company,
			"posting_date": self.date_tested or nowdate(),
			"user_remark": _("Laboratory test {0} on certificate {1}").format(
				self.method_name or "", self.certificate_no or self.name
			),
			"accounts": [
				{
					"account": settings.internal_expense_account,
					"debit_in_account_currency": rate,
					"project": project,
					"cost_center": settings.internal_cost_center or None,
				},
				{
					"account": settings.internal_recovery_account,
					"credit_in_account_currency": rate,
					"cost_center": settings.internal_cost_center or None,
				},
			],
		})
		entry.insert(ignore_permissions=True)
		entry.submit()
		self.db_set("internal_charge_entry", entry.name)

	def internal_charge_rate(self):
		"""What this test is worth, from its method's billing item."""
		item = frappe.db.get_value("Test Method", self.test_method, "result_item")
		if not item:
			return 0

		price_list = self.settings().internal_price_list
		filters = {"item_code": item}
		if price_list:
			filters["price_list"] = price_list
		return frappe.db.get_value("Item Price", filters, "price_list_rate") or 0

	def reverse_internal_charge(self):
		"""Cancelling a certificate must take its cost back off the project.

		The ledger is append-only, so this cancels the journal entry rather
		than deleting it -- the charge and its reversal both stay visible.
		"""
		if not self.internal_charge_entry:
			return
		if frappe.db.get_value("Journal Entry", self.internal_charge_entry, "docstatus") != 1:
			return

		entry = frappe.get_doc("Journal Entry", self.internal_charge_entry)
		entry.flags.ignore_permissions = True
		entry.cancel()

	# ------------------------------------------------------------ certificate

	def verdict_is_printable(self):
		"""Whether this worksheet's verdict may appear on a certificate.

		Limits that came with the method itself are the laboratory's own and
		print normally. A provisional specification is the laboratory's call,
		made in Laboratory Settings: printed with a caveat naming it as
		unconfirmed, or withheld entirely. What it must never do is print as
		though it were confirmed, because that is the laboratory putting its
		name to a limit nobody checked.
		"""
		if not self.specification:
			return True
		if frappe.db.get_value("Specification", self.specification, "status") == "Confirmed":
			return True
		action = self.settings().provisional_verdict_action or "Print with caveat"
		return action == "Print with caveat"

	def verdict_caveat(self):
		"""The line printed beside a verdict that is not fully vouched for."""
		settings = self.settings()
		if not self.overall_verdict:
			return settings.unassessed_note or ""
		if not self.specification:
			return ""
		if frappe.db.get_value("Specification", self.specification, "status") == "Confirmed":
			return ""
		return settings.provisional_verdict_note or ""

	def certificate_layout(self):
		"""The results as the certificate prints them: determinations down the
		page, specimens across it.

		The same orientation the laboratory's own sheets use and the same one
		the entry panel draws, so a technician checking a certificate against
		the worksheet they filled is reading the identical shape. Built here
		rather than in the print format's Jinja so it can be tested, and so a
		second output format later reuses it instead of reimplementing the
		transpose.
		"""
		specimens = sorted({r.specimen_index for r in self.readings if r.specimen_index})

		def collect(rows, code_field):
			ordered, seen = [], {}
			for row in rows:
				code = row.get(code_field)
				if code not in seen:
					seen[code] = {
						"code": code,
						"label": row.label or code,
						"unit": row.unit or "",
						"per_test": not row.specimen_index,
						"cells": {},
					}
					ordered.append(seen[code])
				seen[code]["cells"][row.specimen_index] = row.value
			return ordered

		# outputs already holds only what the method marks as reported --
		# calculate() filters on the way in -- so there is nothing to re-filter
		# here, and no reason to deserialise the method snapshot to do it.
		return {
			"specimens": specimens,
			"determinations": collect(self.readings, "input_code"),
			"results": collect(self.outputs, "output_code"),
		}


@frappe.whitelist()
def get_entry_layout(worksheet):
	"""Everything the entry panel needs to draw itself: the determinations down
	the page, the specimens across it, and the results underneath."""
	doc = frappe.get_doc("Test Worksheet", worksheet)
	doc.check_permission("read")
	method = doc.get_method()

	return {
		"method": {"name": method.test_name, "standard": method.standard, "shape": method.shape},
		"specimen_count": doc.specimen_count or 1,
		"inputs": [
			{"code": r.input_code, "label": r.label, "unit": r.unit, "scope": r.scope, "reqd": r.reqd}
			for r in method.inputs
		],
		"readings": [
			{"specimen_index": r.specimen_index, "input_code": r.input_code, "value": r.value}
			for r in doc.readings
		],
		"outputs": [
			{"specimen_index": r.specimen_index, "output_code": r.output_code, "label": r.label,
			 "unit": r.unit, "value": r.value, "verdict": r.verdict}
			for r in doc.outputs
		],
	}


# ---------------------------------------------------------------------------
# Reading templates and uploads.
#
# The client asked for "an uploader for each method". The uploader is one piece
# of code; it is the TEMPLATE that is per method, and it is DERIVED from the
# method rather than written by hand. A method already declares its inputs,
# their codes, their units and whether they are taken per specimen or per test
# -- which is precisely, and exactly, what a template needs. Hand-writing
# twenty-three of them means the twenty-fourth method ships without one, and
# every method that later gains an input keeps a template that is quietly wrong.
#
# Why not Frappe's Data Import: prepare_readings() rebuilds the readings table
# from the method on every save, keeping only rows whose (specimen_index,
# input_code) the method declares. Anything else is dropped in silence. Proven
# on this bench: four imported rows, two kept, two discarded with no error, and
# the worksheet then computed an average from one specimen of two and saved it
# without complaint. An import path for a laboratory has to be louder than that.
# ---------------------------------------------------------------------------

TEMPLATE_NOTE = "Do not edit this row"


def _template_grid(doc, method):
	"""The rows and columns of this method's template, labels and codes both."""
	per_specimen = [r for r in method.inputs if r.scope == "Per Specimen"]
	per_test = [r for r in method.inputs if r.scope != "Per Specimen"]
	count = max(1, int(doc.specimen_count or 1))
	return per_specimen, per_test, count


@frappe.whitelist()
def reading_template(worksheet):
	"""A CSV laid out exactly like the sheet on screen, for this method.

	Determinations down, specimens across. The technician sees labels and units;
	the codes travel in a header row marked "Do not edit this row", so a file
	that comes back can be matched to determinations without asking anybody to
	learn that the mass of the original specimen is called m1.
	"""
	doc = frappe.get_doc("Test Worksheet", worksheet)
	doc.check_permission("read")
	method = doc.get_method()
	per_specimen, per_test, count = _template_grid(doc, method)

	if not method.inputs:
		frappe.throw(_("{0} declares no readings, so there is nothing to fill in.")
		             .format(method.test_name), title=_("Nothing to template"))

	rows = [
		[f"# {method.test_name} ({method.standard or _('no standard')}) — {doc.name}"],
		[f"# {_('Fill the value columns only. Leave a cell empty for a reading not taken.')}"],
		[TEMPLATE_NOTE, "code"] + [f"specimen_{i}" for i in range(1, count + 1)],
		[_("Determination"), _("Unit")] + [f"{_('Specimen')} {i}" for i in range(1, count + 1)],
	]
	for r in per_specimen:
		rows.append([r.label or r.input_code, r.unit or ""] + [""] * count)
	for r in per_test:
		# One value for the whole test, so it occupies the first column only.
		rows.append([r.label or r.input_code, r.unit or ""] + [""] + ["—"] * (count - 1))

	# The code row has to line up with the label rows underneath it.
	codes = [r.input_code for r in per_specimen] + [r.input_code for r in per_test]
	for offset, code in enumerate(codes):
		rows[4 + offset][1] = code

	import csv
	import io

	buffer = io.StringIO()
	csv.writer(buffer).writerows(rows)
	return {"filename": f"{doc.name}_readings.csv", "csv": buffer.getvalue()}


@frappe.whitelist()
def upload_readings(worksheet, content):
	"""Place the values from a filled template onto this worksheet.

	Refuses loudly and says which row is wrong. A laboratory would rather be
	stopped than handed a result computed from a file it half understood.
	"""
	doc = frappe.get_doc("Test Worksheet", worksheet)
	doc.check_permission("write")
	if doc.docstatus:
		frappe.throw(_("This worksheet has been submitted. Readings cannot be changed."),
		             title=_("Already submitted"))

	method = doc.get_method()
	per_specimen, per_test, count = _template_grid(doc, method)
	declared = {r.input_code: r for r in method.inputs}

	import csv
	import io

	table = [row for row in csv.reader(io.StringIO(content))
	         if row and not row[0].startswith("#")]
	if not table:
		frappe.throw(_("That file has no rows in it."), title=_("Empty file"))

	header = table[0]
	if header[0] != TEMPLATE_NOTE:
		frappe.throw(
			_("That file did not come from this worksheet's template — its first "
			  "column should read {0}. Use Download Template, fill the value "
			  "columns, and upload the same file.").format(frappe.bold(TEMPLATE_NOTE)),
			title=_("Not a reading template"))

	columns = len(header) - 2
	if columns != count:
		frappe.throw(
			_("The file has {0} specimen column(s); this worksheet has {1}. Download "
			  "the template again — the specimen count has changed since that file "
			  "was made.").format(columns, count),
			title=_("Specimen count does not match"))

	placed, problems = 0, []
	values = {}
	for line, row in enumerate(table[2:], start=1):   # skip code row and label row
		code = (row[1] if len(row) > 1 else "").strip()
		if not code:
			continue
		if code not in declared:
			problems.append(_("row {0}: {1} is not a reading this method takes")
			                .format(line, frappe.bold(code)))
			continue
		per_spec = declared[code].scope == "Per Specimen"
		for column in range(count):
			raw = (row[2 + column] if len(row) > 2 + column else "").strip()
			if raw in ("", "—", "-"):
				continue
			if not per_spec and column > 0:
				problems.append(_("row {0}: {1} is taken once for the whole test, "
				                  "but a value was given for specimen {2}")
				                .format(line, frappe.bold(code), column + 1))
				continue
			try:
				number = float(raw)
			except ValueError:
				problems.append(_("row {0}, specimen {1}: {2} is not a number")
				                .format(line, column + 1, frappe.bold(raw)))
				continue
			values[(0 if not per_spec else column + 1, code)] = number

	if problems:
		frappe.throw(
			_("Nothing was changed. This file has {0} problem(s):").format(len(problems))
			+ "<br><br>" + "<br>".join(problems[:12]),
			title=_("The file was not accepted"))

	if not values:
		frappe.throw(_("Every value column in that file is empty."),
		             title=_("No readings to place"))

	for reading in doc.readings:
		key = (reading.specimen_index, reading.input_code)
		if key in values:
			reading.value = values[key]
			reading.has_value = 1
			placed += 1

	doc.save()
	frappe.db.commit()
	return {"placed": placed, "worksheet": doc.name}


@frappe.whitelist()
def governing_limits(worksheet):
	"""The limits this worksheet is actually judged against, for the charts.

	Not the method's acceptance rows. The specification named on the job wins
	over them -- the same test is acceptable for a sub-base and not for a
	wearing course -- and the verdict has always been decided that way.

	The charts read the method snapshot when they were first written, so on any
	worksheet whose job carried a specification they drew the method's fallback
	limit beside a verdict decided by the specification's. Two different numbers
	on one screen, both labelled as the limit, and the one drawn as a line was
	the one that did not apply.
	"""
	doc = frappe.get_doc("Test Worksheet", worksheet)
	doc.check_permission("read")
	rules = doc.governing_rules(doc.get_method())
	return [
		{
			"output_code": r.output_code,
			"operator": r.operator,
			"min_value": r.min_value,
			"max_value": r.max_value,
			"source": _("Specification {0}").format(doc.specification)
			if doc.specification and getattr(r, "parenttype", "") == "Specification"
			else _("Method"),
		}
		for r in rules
	]
