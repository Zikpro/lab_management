# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""How long certificates actually took, measured the way a client feels it.

From the date the sample was received to the date the certificate was issued
-- not from the date testing started. A sample that sat on a shelf for a week
before anyone touched it was still a week late from the client's side, and
measuring from date_tested would hide exactly that.
"""

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	rows = data(filters)
	return columns(), rows, None, chart(rows)


def columns():
	return [
		{"label": _("Certificate"), "fieldname": "certificate_no", "fieldtype": "Data", "width": 140},
		{"label": _("Days"), "fieldname": "turnaround_days", "fieldtype": "Int", "width": 80},
		{"label": _("Test"), "fieldname": "method_name", "fieldtype": "Data", "width": 200},
		{"label": _("Client"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 150},
		{"label": _("Technician"), "fieldname": "technician", "fieldtype": "Link", "options": "User", "width": 150},
		{"label": _("Received"), "fieldname": "date_received", "fieldtype": "Date", "width": 110},
		{"label": _("Issued"), "fieldname": "issued_on", "fieldtype": "Date", "width": 110},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": _("Worksheet"), "fieldname": "worksheet", "fieldtype": "Link", "options": "Test Worksheet", "width": 130},
	]


def data(filters):
	conditions, values = [], {}
	if filters.get("from_date"):
		conditions.append("date(w.issued_on) >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conditions.append("date(w.issued_on) <= %(to_date)s")
		values["to_date"] = filters["to_date"]
	if filters.get("customer"):
		conditions.append("w.customer = %(customer)s")
		values["customer"] = filters["customer"]
	if filters.get("project"):
		conditions.append("w.project = %(project)s")
		values["project"] = filters["project"]
	where = (" and " + " and ".join(conditions)) if conditions else ""

	return frappe.db.sql(
		f"""
		select
			w.certificate_no, w.name as worksheet, w.method_name, w.customer, w.project,
			w.technician, j.date_received, date(w.issued_on) as issued_on,
			datediff(date(w.issued_on), j.date_received) as turnaround_days
		from `tabTest Worksheet` w
		inner join `tabLaboratory Job` j on j.name = w.job
		where w.docstatus = 1
			and w.issued_on is not null
			and j.date_received is not null
			{where}
		order by w.issued_on desc
		""",
		values,
		as_dict=True,
	)


def chart(rows):
	"""Mean days by test, so the slow tests are obvious rather than inferred."""
	if not rows:
		return None

	totals = {}
	for row in rows:
		label = row.get("method_name") or _("Unnamed")
		bucket = totals.setdefault(label, [0, 0])
		bucket[0] += row.get("turnaround_days") or 0
		bucket[1] += 1

	labels = sorted(totals)
	return {
		"data": {
			"labels": labels,
			"datasets": [{
				"name": _("Average days"),
				"values": [round(totals[k][0] / totals[k][1], 1) for k in labels],
			}],
		},
		"type": "bar",
	}
