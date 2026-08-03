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
	]


def data(filters):
	horizon = int(filters.get("within_days") or DEFAULT_HORIZON_DAYS)

	rows = frappe.db.sql(
		"""
		select
			a.name as asset, a.asset_name, a.custom_calibration_due as calibration_due,
			datediff(a.custom_calibration_due, curdate()) as days_remaining,
			max(w.date_tested) as last_used,
			count(distinct w.name) as usage_count
		from `tabAsset` a
		inner join `tabTest Equipment` e on e.asset = a.name
		inner join `tabTest Worksheet` w on w.name = e.parent
		where a.docstatus < 2
			and a.custom_calibration_due is not null
			and datediff(a.custom_calibration_due, curdate()) <= %(horizon)s
		group by a.name, a.asset_name, a.custom_calibration_due
		order by a.custom_calibration_due
		""",
		{"horizon": horizon},
		as_dict=True,
	)

	today = getdate(nowdate())
	for row in rows:
		row["status"] = _("Expired") if getdate(row["calibration_due"]) < today else _("Due soon")
	return rows
