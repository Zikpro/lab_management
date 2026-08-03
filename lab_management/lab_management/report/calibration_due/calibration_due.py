# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Apparatus whose calibration is running out, or already has.

Only instruments the laboratory has actually used on a worksheet. The
company's whole fixed asset register is not the laboratory's problem, and
listing all of it would bury the few rows that matter -- the same reason the
daily alert is scoped this way.
"""

import frappe
from frappe import _

from lab_management.lab_management.report.report_utils import where_clause
from frappe.utils import getdate, nowdate

DEFAULT_HORIZON_DAYS = 60


def execute(filters=None):
	filters = filters or {}
	if not frappe.get_meta("Asset").has_field("custom_calibration_due"):
		frappe.msgprint(
			_("Calibration dates are not set up yet. Run a migrate to add the field to Asset.")
		)
		return columns(), []
	return columns(), data(filters)


def columns():
	return [
		{"label": _("Apparatus"), "fieldname": "asset", "fieldtype": "Link", "options": "Asset", "width": 150},
		{"label": _("Name"), "fieldname": "asset_name", "fieldtype": "Data", "width": 200},
		{"label": _("Calibration Due"), "fieldname": "calibration_due", "fieldtype": "Date", "width": 130},
		{"label": _("Days"), "fieldname": "days_remaining", "fieldtype": "Int", "width": 80},
		{"label": _("Status"), "fieldname": "status", "fieldtype": "Data", "width": 120},
		{"label": _("Last Used"), "fieldname": "last_used", "fieldtype": "Date", "width": 110},
		{"label": _("Worksheets"), "fieldname": "usage_count", "fieldtype": "Int", "width": 100},
		{"label": _("Projects"), "fieldname": "projects", "fieldtype": "Data", "width": 200},
	]


def data(filters):
	where, values = where_clause(
		filters,
		# An instrument has no project of its own; it belongs to the work it
		# was used on, so "project" means "apparatus this project relied on".
		{"project": "w.project"},
		date_column="a.custom_calibration_due",
	)
	# Zero is a question people genuinely ask -- "what is out of calibration
	# right now", as opposed to "what is coming up". Treating it as unset,
	# which `or` does, answered that question with the full sixty-day list:
	# instruments still in calibration, shown to someone asking which ones
	# they must stop using. Only a blank filter means "use the default".
	within_days = filters.get("within_days")
	values["horizon"] = (
		DEFAULT_HORIZON_DAYS if within_days in (None, "") else int(within_days)
	)

	rows = frappe.db.sql(
		f"""
		select
			a.name as asset, a.asset_name, a.custom_calibration_due as calibration_due,
			datediff(a.custom_calibration_due, %(today)s) as days_remaining,
			max(w.date_tested) as last_used,
			count(distinct w.name) as usage_count,
			group_concat(distinct w.project order by w.project separator ', ') as projects
		from `tabAsset` a
		inner join `tabTest Equipment` e on e.asset = a.name
		inner join `tabTest Worksheet` w on w.name = e.parent
		where a.docstatus < 2
			and a.custom_calibration_due is not null
			and datediff(a.custom_calibration_due, %(today)s) <= %(horizon)s
			{where}
		group by a.name, a.asset_name, a.custom_calibration_due
		order by a.custom_calibration_due
		""",
		values,
		as_dict=True,
	)

	today = getdate(nowdate())
	for row in rows:
		row["status"] = _("Expired") if getdate(row["calibration_due"]) < today else _("Due soon")
	return rows
