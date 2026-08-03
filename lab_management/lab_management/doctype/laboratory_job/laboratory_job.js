// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

frappe.ui.form.on("Laboratory Job", {
	refresh(frm) {
		if (frm.is_new()) return;

		// Internal work is charged to its project when the certificate is
		// issued, so there is nothing here to invoice.
		if (frm.doc.is_internal) {
			frm.dashboard.add_comment(
				__("Internal work. Tests post as a cost to {0} when authorised, rather than being invoiced.", [
					frm.doc.project || __("the project"),
				]),
				"blue",
				true
			);
			return;
		}

		frm.add_custom_button(__("Sales Invoice"), () => frm.trigger("create_sales_invoice"), __("Create"));
	},

	create_sales_invoice(frm) {
		frappe.call({
			method: "lab_management.billing.create_sales_invoice",
			args: { job: frm.doc.name },
			freeze: true,
			freeze_message: __("Building the invoice…"),
			callback(r) {
				if (r.message) {
					frappe.set_route("Form", "Sales Invoice", r.message);
				}
			},
		});
	},
});
