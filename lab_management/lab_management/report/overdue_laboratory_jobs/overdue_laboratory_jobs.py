# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Jobs past the date the client was promised.

A job's own Required By wins when it is set; otherwise the standard
turnaround in Laboratory Settings is counted from the date it was received.
Turnaround is a promise to a client, so the promise on the job itself has to
outrank the laboratory's default.
"""

import frappe
from frappe import _

from lab_management.lab_management.report.report_utils import where_clause

DEFAULT_TURNAROUND_DAYS = 5


def execute(filters=None):
	filters = filters or {}
	return columns(), data(filters)


def columns():
	return [
		{"label": _("Job"), "fieldname": "job", "fieldtype": "Link", "options": "Laboratory Job", "width": 130},
		{"label": _("Overdue (Days)"), "fieldname": "days_overdue", "fieldtype": "Int", "width": 120},
		{"label": _("Client"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 160},
		{"label": _("Due"), "fieldname": "due_date", "fieldtype": "Date", "width": 110},
		{"label": _("Received"), "fieldname": "date_received", "fieldtype": "Date", "width": 110},
		{"label": _("Samples"), "fieldname": "samples", "fieldtype": "Int", "width": 90},
		{"label": _("Certified"), "fieldname": "certified", "fieldtype": "Int", "width": 90},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 110},
	]


def data(filters):
	settings = frappe.get_single("Laboratory Settings")
	values = {"turnaround": int(settings.standard_turnaround_days or DEFAULT_TURNAROUND_DAYS)}

	where, filter_values = where_clause(
		filters,
		{"customer": "j.customer", "project": "j.project"},
		date_column="j.date_received",
	)
	values.update(filter_values)

	return frappe.db.sql(
		f"""
		select
			j.name as job, j.customer, j.project, j.date_received, j.status,
			coalesce(j.required_by, date_add(j.date_received, interval %(turnaround)s day)) as due_date,
			datediff(
				curdate(),
				coalesce(j.required_by, date_add(j.date_received, interval %(turnaround)s day))
			) as days_overdue,
			(select count(*) from `tabLaboratory Sample` s where s.job = j.name) as samples,
			(select count(*) from `tabTest Worksheet` w
				where w.job = j.name and w.docstatus = 1) as certified
		from `tabLaboratory Job` j
		where j.status not in ('Completed', 'Cancelled')
			and j.date_received is not null
			and coalesce(j.required_by, date_add(j.date_received, interval %(turnaround)s day)) < curdate()
			{where}
		order by days_overdue desc, j.name
		""",
		values,
		as_dict=True,
	)
