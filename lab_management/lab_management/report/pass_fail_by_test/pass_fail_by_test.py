# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""How often each test passes, and against which limits.

Counts only certificates judged against a Confirmed specification. A
provisional limit is a starting suggestion, and counting results against
suggestions would produce a compliance rate that means nothing -- worse, one
that looks like it means something.

An empty report therefore does not mean the material is fine. It means no
confirmed limits exist yet, and the Unassessed column says how many results
are waiting on that.
"""

import frappe
from frappe import _

from lab_management.lab_management.report.report_utils import where_clause


def execute(filters=None):
	filters = filters or {}
	return columns(), data(filters)


def columns():
	return [
		{"label": _("Test"), "fieldname": "method_name", "fieldtype": "Data", "width": 230},
		{"label": _("Assessed"), "fieldname": "assessed", "fieldtype": "Int", "width": 90},
		{"label": _("Pass"), "fieldname": "passed", "fieldtype": "Int", "width": 80},
		{"label": _("Fail"), "fieldname": "failed", "fieldtype": "Int", "width": 80},
		{"label": _("Pass Rate"), "fieldname": "pass_rate", "fieldtype": "Percent", "width": 110},
		{"label": _("Unassessed"), "fieldname": "unassessed", "fieldtype": "Int", "width": 110},
	]


def data(filters):
	where, values = where_clause(
		filters,
		{"customer": "w.customer", "project": "w.project"},
		date_column="date(w.issued_on)",
	)

	rows = frappe.db.sql(
		f"""
		select
			w.method_name,
			sum(case when coalesce(s.status = 'Confirmed', 1) and w.overall_verdict is not null then 1 else 0 end) as assessed,
			sum(case when coalesce(s.status = 'Confirmed', 1) and w.overall_verdict like %(pass_like)s then 1 else 0 end) as passed,
			sum(case when coalesce(s.status = 'Confirmed', 1) and w.overall_verdict is not null
					  and w.overall_verdict not like %(pass_like)s then 1 else 0 end) as failed,
			sum(case when not coalesce(s.status = 'Confirmed', 1) or w.overall_verdict is null then 1 else 0 end) as unassessed
		from `tabTest Worksheet` w
		left join `tabSpecification` s on s.name = w.specification
		where w.docstatus = 1 {where}
		group by w.method_name
		order by w.method_name
		""",
		{**values, "pass_like": "%Comply%"},
		as_dict=True,
	)

	for row in rows:
		# "Does not comply" contains "Comply", so it is excluded above rather
		# than matched here; this only turns the counts into a rate.
		row["pass_rate"] = round(row["passed"] / row["assessed"] * 100, 1) if row["assessed"] else 0
	return rows
