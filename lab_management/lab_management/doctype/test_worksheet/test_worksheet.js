// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

frappe.ui.form.on("Test Worksheet", {
	setup(frm) {
		// A soil method on an aggregate sample is a mistake, not a choice, so
		// it is never offered. The server refuses it too -- this only saves the
		// technician from finding out the hard way.
		frm.set_query("test_method", () => {
			const filters = { docstatus: 1, is_active: 1 };
			if (frm.doc.material_stream) {
				filters.material_stream = frm.doc.material_stream;
			}
			return { filters };
		});

		frm.set_query("sample", () => ({ filters: { status: ["!=", "Disposed"] } }));
	},

	onload(frm) {
		if (frm.is_new() && !frm.doc.technician) {
			frm.set_value("technician", frappe.session.user);
		}
	},

	refresh(frm) {
		frm.trigger("draw_entry_panel");

		// The readings table is the store; the panel above it is the way in.
		// Showing both invites someone to edit the same number in two places.
		frm.toggle_display("readings", false);

		if (frm.doc.docstatus === 1 && frm.doc.certificate_no) {
			frm.dashboard.add_indicator(
				__("Certificate {0}{1}", [
					frm.doc.certificate_no,
					frm.doc.certificate_revision ? ` rev ${frm.doc.certificate_revision}` : "",
				]),
				"green"
			);
		}
	},

	draw_entry_panel(frm) {
		const wrapper = frm.get_field("entry_panel").$wrapper;
		frm.entry_panel = new lab_management.EntryPanel(frm, wrapper);
		frm.entry_panel.render();
	},

	sample(frm) {
		// Changing the sample can invalidate the chosen method.
		if (frm.doc.test_method && frm.doc.material_stream) {
			frappe.db.get_value("Test Method", frm.doc.test_method, "material_stream").then((r) => {
				const stream = r.message && r.message.material_stream;
				if (stream && stream !== frm.doc.material_stream) {
					frm.set_value("test_method", null);
					frappe.show_alert({
						message: __("Test method cleared: it does not apply to a {0} sample.", [
							frm.doc.material_stream,
						]),
						indicator: "orange",
					});
				}
			});
		}
	},

	test_method(frm) {
		if (!frm.doc.test_method) return;
		// The determinations belong to the method, so they are laid out server
		// side on save. Saving early means the technician sees the sheet at once.
		if (!frm.is_new() && !frm.doc.readings.length) {
			frm.save();
		}
	},

	specimen_count(frm) {
		if (!frm.is_new() && frm.doc.test_method) {
			frm.save();
		}
	},
});

// Recalculate as readings change, but let the server decide the numbers.
frappe.ui.form.on("Test Reading", {
	value(frm) {
		frm.dirty();
	},
});
