# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Tests that are finished but not yet signed.

A worksheet only appears here once it has produced results, so a half-filled
sheet the technician is still working on is not mistaken for something
waiting on a signatory. This is the queue an Authorised Signatory works from.
"""

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	return columns(), data(filters)


def columns():
	return [
		{"label": _("Worksheet"), "fieldname": "worksheet", "fieldtype": "Link", "options": "Test Worksheet", "width": 130},
		{"label": _("Waiting (Days)"), "fieldname": "waiting_days", "fieldtype": "Int", "width": 120},
		{"label": _("Test"), "fieldname": "method_name", "fieldtype": "Data", "width": 200},
		{"label": _("Sample"), "fieldname": "sample", "fieldtype": "Link", "options": "Laboratory Sample", "width": 120},
		{"label": _("Client"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 150},
		{"label": _("Technician"), "fieldname": "technician", "fieldtype": "Link", "options": "User", "width": 160},
		{"label": _("Date Tested"), "fieldname": "date_tested", "fieldtype": "Date", "width": 110},
		{"label": _("Project"), "fieldname": "project", "fieldtype": "Link", "options": "Project", "width": 150},
		{"label": _("Result"), "fieldname": "overall_verdict", "fieldtype": "Data", "width": 130},
	]


def data(filters):
	conditions, values = [], {}
	if filters.get("technician"):
		conditions.append("w.technician = %(technician)s")
		values["technician"] = filters["technician"]
	if filters.get("customer"):
		conditions.append("w.customer = %(customer)s")
		values["customer"] = filters["customer"]
	if filters.get("project"):
		conditions.append("w.project = %(project)s")
		values["project"] = filters["project"]
	if filters.get("from_date"):
		conditions.append("w.date_tested >= %(from_date)s")
		values["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conditions.append("w.date_tested <= %(to_date)s")
		values["to_date"] = filters["to_date"]
	where = (" and " + " and ".join(conditions)) if conditions else ""

	return frappe.db.sql(
		f"""
		select
			w.name as worksheet, w.method_name, w.sample, w.customer, w.project,
			w.technician, w.date_tested, w.overall_verdict,
			datediff(curdate(), w.date_tested) as waiting_days
		from `tabTest Worksheet` w
		where w.docstatus = 0
			-- results exist, so the bench work is done
			and exists (select 1 from `tabTest Output` o where o.parent = w.name)
			{where}
		order by waiting_days desc, w.name
		""",
		values,
		as_dict=True,
	)
