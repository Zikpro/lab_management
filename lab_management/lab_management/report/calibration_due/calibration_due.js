// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

// Dates are left empty on purpose. These are the lists someone works
// from, and a default window would quietly hide the oldest rows --
// which are the ones that matter most.
frappe.query_reports["Calibration Due"] = {
	filters: [
		{
			fieldname: "project",
			label: __("Project"),
			fieldtype: "Link",
			options: "Project",
		},
		{
			fieldname: "from_date",
			label: __("Due From"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("Due To"),
			fieldtype: "Date",
		},
		{
			fieldname: "within_days",
			label: __("Within (Days)"),
			fieldtype: "Int",
			default: 60,
		},
	],
};
