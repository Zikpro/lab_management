# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""What has arrived and not yet been tested — the laboratory's inbox.

Ordered oldest first, because the question this answers is "what is being
forgotten", not "what came in today".
"""

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	return columns(), data(filters)


def columns():
	return [
		{"label": _("Sample"), "fieldname": "sample", "fieldtype": "Link", "options": "Laboratory Sample", "width": 120},
		{"label": _("Waiting (Days)"), "fieldname": "waiting_days", "fieldtype": "Int", "width": 120},
		{"label": _("Job"), "fieldname": "job", "fieldtype": "Link", "options": "Laboratory Job", "width": 130},
		{"label": _("Client"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 150},
		{"label": _("Material"), "fieldname": "material_stream", "fieldtype": "Data", "width": 100},
		{"label": _("Description"), "fieldname": "sample_description", "fieldtype": "Data", "width": 200},
		{"label": _("Date Sampled"), "fieldname": "date_sampled", "fieldtype": "Date", "width": 110},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 100},
	]


def data(filters):
	conditions, values = [], {}
	if filters.get("customer"):
		conditions.append("j.customer = %(customer)s")
		values["customer"] = filters["customer"]
	if filters.get("material_stream"):
		conditions.append("s.material_stream = %(material_stream)s")
		values["material_stream"] = filters["material_stream"]
	if filters.get("project"):
		conditions.append("coalesce(s.project, j.project) = %(project)s")
		values["project"] = filters["project"]
	if filters.get("from_date"):
		conditions.append("coalesce(j.date_received, s.date_sampled) >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conditions.append("coalesce(j.date_received, s.date_sampled) <= %(to_date)s")
		values["to_date"] = filters["to_date"]

	where = (" and " + " and ".join(conditions)) if conditions else ""

	return frappe.db.sql(
		f"""
		select
			s.name as sample, s.job, j.customer, s.material_stream,
			s.sample_description, s.date_sampled, s.status,
			coalesce(s.project, j.project) as project,
			datediff(curdate(), coalesce(j.date_received, s.date_sampled)) as waiting_days
		from `tabLaboratory Sample` s
		inner join `tabLaboratory Job` j on j.name = s.job
		where s.status in ('Received', 'In Testing')
			and j.status not in ('Completed', 'Cancelled')
			-- nothing authorised against it yet
			and not exists (
				select 1 from `tabTest Worksheet` w
				where w.sample = s.name and w.docstatus = 1
			)
			{where}
		order by waiting_days desc, s.name
		""",
		values,
		as_dict=True,
	)
