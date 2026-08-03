// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

frappe.ui.form.on("Specification", {
	refresh(frm) {
		frm.set_query("test_method", "limits", () => ({
			filters: { docstatus: 1, is_active: 1 },
		}));
		frm.trigger("show_provisional_warning");
	},

	status(frm) {
		frm.trigger("show_provisional_warning");
	},

	show_provisional_warning(frm) {
		const wrapper = frm.get_field("provisional_warning").$wrapper;
		if (frm.doc.status !== "Provisional") {
			wrapper.empty();
			return;
		}
		// Said on the record itself, because someone reading a result against
		// these limits needs to know they are unverified at that moment --
		// not later, in a note somewhere else.
		wrapper.html(`
			<div class="form-message orange">
				${__("These limits are provisional. Results are still measured against them, but no certificate will print a pass or fail until the status is Confirmed.")}
			</div>`);
	},
});
