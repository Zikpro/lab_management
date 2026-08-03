// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

// Dates are left empty on purpose. These are the lists someone works
// from, and a default window would quietly hide the oldest rows --
// which are the ones that matter most.
frappe.query_reports["Samples Awaiting Testing"] = {
	filters: [
		{
			fieldname: "project",
			label: __("Project"),
			fieldtype: "Link",
			options: "Project",
		},
		{
			fieldname: "from_date",
			label: __("Received From"),
			fieldtype: "Date",
		},
		{
			fieldname: "to_date",
			label: __("Received To"),
			fieldtype: "Date",
		},
		{
			fieldname: "customer",
			label: __("Client"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "material_stream",
			label: __("Material"),
			fieldtype: "Select",
			options: "\nAggregate\nSoil\nRock\nConcrete\nOther",
		},
	],
};
