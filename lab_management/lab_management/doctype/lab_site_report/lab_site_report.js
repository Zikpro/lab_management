// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

// `samples` is a Table MultiSelect, which takes the TWO-argument set_query: the
// three-argument form reaches for a grid a MultiSelect does not have and aborts
// the form render (a defect the construction app's site report shipped with once).
frappe.ui.form.on("Lab Site Report", {
	setup(frm) {
		frm.set_query("samples", () => (frm.doc.job ? { filters: { job: frm.doc.job } } : {}));
	},

	job(frm) {
		// Samples belong to one job, so a change of job leaves rows pointing at another's.
		if ((frm.doc.samples || []).length) {
			frm.clear_table("samples");
			frm.refresh_field("samples");
		}
		if (!frm.doc.job) {
			return;
		}
		// The fetches fill only EMPTY fields, so a change of job would keep the old
		// job's client and place.
		frappe.db
			.get_value("Laboratory Job", frm.doc.job, [
				"customer",
				"project",
				"site_location",
				"coordinates",
			])
			.then((r) => {
				const job = r.message || {};
				frm.set_value({
					customer: job.customer || frm.doc.customer,
					project: job.project || frm.doc.project,
					location: job.site_location || frm.doc.location,
					coordinates: job.coordinates || frm.doc.coordinates,
				});
			});
	},
});
