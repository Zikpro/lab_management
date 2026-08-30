# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Book in a whole run of tests from one file.

The per-worksheet template fills readings on a worksheet somebody has already
created. That is the right tool for one test. It is the wrong tool for a pour
that produced twenty cubes, where the work is not typing the readings but
creating twenty worksheets to type them into.

So: choose the METHOD first -- the reading columns cannot be laid out until the
method is known, because the determinations are the method's -- then each ROW of
the file is a complete worksheet. Sample, date, technician, apparatus, readings.

WHAT THIS DELIBERATELY DOES NOT DO

It never submits. Submitting is authorising, and authorising needs a second pair
of eyes and an apparatus in calibration. A bulk import that submitted would
drive straight through the separation of duties the certificate depends on --
the one thing that makes a certificate worth issuing. Everything lands as a
draft with its results already calculated, and a signatory still authorises each
one.

It also refuses the whole file rather than importing the good rows. Twenty
worksheets of which some exist is worse than none: nobody can tell by looking
which half arrived.
"""

import csv
import io

import frappe
from frappe import _

MARKER = "Do not edit this row"
FIXED = ("sample", "date_tested", "technician", "apparatus")


def _columns(method):
	"""The reading columns for this method: one per determination per specimen."""
	count = max(1, int(method.specimen_count or 1))
	columns = []
	for row in method.inputs:
		if row.scope == "Per Specimen":
			for i in range(1, count + 1):
				columns.append((f"{row.input_code}_s{i}", row.input_code, i,
				                f"{row.label or row.input_code} — specimen {i}"))
		else:
			columns.append((f"{row.input_code}", row.input_code, 0,
			                f"{row.label or row.input_code} (whole test)"))
	return columns


@frappe.whitelist()
def batch_template(method):
	"""A file whose every row is a worksheet waiting to be created."""
	doc = frappe.get_doc("Test Method", method)
	doc.check_permission("read")
	if not doc.inputs:
		frappe.throw(_("{0} declares no readings, so there is nothing to import.")
		             .format(doc.test_name), title=_("Nothing to template"))

	columns = _columns(doc)
	rows = [
		[f"# {doc.test_name} ({doc.standard or _('no standard')}) — batch worksheet import"],
		[f"# {_('One row per worksheet. Every worksheet is created as a DRAFT.')}"],
		[f"# {_('apparatus is optional here, but a worksheet cannot be authorised without it.')}"],
		# the marker row also carries the method, so a file cannot be uploaded
		# against a different test whose reading columns mean something else
		[MARKER, method],
		# the machine header: the names upload_worksheets matches on
		list(FIXED) + [c[0] for c in columns],
		# and the one a person reads
		[_("Sample"), _("Date Tested"), _("Technician"), _("Apparatus")]
		+ [c[3] for c in columns],
	]

	buffer = io.StringIO()
	csv.writer(buffer).writerows(rows)
	return {"filename": f"{frappe.scrub(doc.test_name)}_batch.csv", "csv": buffer.getvalue()}


@frappe.whitelist()
def upload_worksheets(method, content):
	"""Create one draft worksheet per row, or refuse the file and create none."""
	doc = frappe.get_doc("Test Method", method)
	doc.check_permission("read")
	frappe.has_permission("Test Worksheet", "create", throw=True)

	columns = _columns(doc)
	by_name = {c[0]: c for c in columns}

	table = [r for r in csv.reader(io.StringIO(content)) if r and not r[0].startswith("#")]
	if not table:
		frappe.throw(_("That file has no rows in it."), title=_("Empty file"))
	if table[0][0] != MARKER:
		frappe.throw(
			_("That file did not come from a batch template — its first column should "
			  "read {0}.").format(frappe.bold(MARKER)), title=_("Not a batch template"))
	named_method = table[0][1] if len(table[0]) > 1 else None
	if named_method and named_method != method:
		frappe.throw(
			_("That file was made for {0}, not {1}. The reading columns belong to the "
			  "method, so they do not carry across.").format(
				frappe.bold(named_method), frappe.bold(method)),
			title=_("Wrong method"))

	heading = table[1]
	stream = doc.material_stream
	planned, problems = [], []

	for line, row in enumerate(table[3:], start=1):
		if not any((cell or "").strip() for cell in row):
			continue
		values = dict(zip(heading, row))
		sample = (values.get("sample") or "").strip()
		if not sample:
			problems.append(_("row {0}: no sample").format(line))
			continue
		if not frappe.db.exists("Laboratory Sample", sample):
			problems.append(_("row {0}: sample {1} does not exist").format(line, frappe.bold(sample)))
			continue
		sample_stream = frappe.db.get_value("Laboratory Sample", sample, "material_stream")
		if stream and sample_stream and stream != sample_stream:
			problems.append(
				_("row {0}: {1} is a {2} sample and {3} is a {4} test").format(
					line, frappe.bold(sample), sample_stream, doc.test_name, stream))
			continue

		technician = (values.get("technician") or "").strip() or frappe.session.user
		if not frappe.db.exists("User", technician):
			problems.append(_("row {0}: {1} is not a user").format(line, frappe.bold(technician)))
			continue

		apparatus = (values.get("apparatus") or "").strip()
		if apparatus and not frappe.db.exists("Asset", apparatus):
			problems.append(_("row {0}: apparatus {1} does not exist").format(line, frappe.bold(apparatus)))
			continue

		readings = {}
		for name, (_col, code, index, label) in by_name.items():
			raw = (values.get(name) or "").strip()
			if raw in ("", "—", "-"):
				continue
			try:
				readings[(index, code)] = float(raw)
			except ValueError:
				problems.append(_("row {0}: {1} is not a number for {2}").format(
					line, frappe.bold(raw), label))

		planned.append({
			"sample": sample,
			"date_tested": (values.get("date_tested") or "").strip() or frappe.utils.today(),
			"technician": technician,
			"apparatus": apparatus,
			"readings": readings,
		})

	if problems:
		frappe.throw(
			_("Nothing was created. This file has {0} problem(s):").format(len(problems))
			+ "<br><br>" + "<br>".join(problems[:12]), title=_("The file was not accepted"))
	if not planned:
		frappe.throw(_("That file has no worksheet rows in it."), title=_("Nothing to create"))

	created = []
	for plan in planned:
		ws = frappe.get_doc({
			"doctype": "Test Worksheet",
			"sample": plan["sample"],
			"test_method": method,
			"technician": plan["technician"],
			"date_tested": plan["date_tested"],
		})
		if plan["apparatus"]:
			ws.append("equipment", {"asset": plan["apparatus"]})
		ws.insert()
		# readings exist only after the method has laid them out, which insert did
		placed = 0
		for reading in ws.readings:
			key = (reading.specimen_index, reading.input_code)
			if key in plan["readings"]:
				reading.value = plan["readings"][key]
				reading.has_value = 1
				placed += 1
		if placed:
			ws.save()
		created.append(ws.name)

	frappe.db.commit()
	return {"created": created, "count": len(created)}
