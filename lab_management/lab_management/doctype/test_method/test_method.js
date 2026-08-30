// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

// Booking in a whole run of tests. The reading columns cannot be laid out until
// the method is known -- the determinations are the method's -- so the method is
// chosen by being ON it, and the template is generated from this record.
frappe.ui.form.on("Test Method", {
	refresh(frm) {
		if (frm.is_new()) return;

		frm.add_custom_button(__("Batch Template"), () => {
			frappe.call({
				method: "lab_management.batch_import.batch_template",
				args: { method: frm.doc.name },
				freeze: true,
			}).then((r) => {
				if (!r.message) return;
				const blob = new Blob([r.message.csv], { type: "text/csv;charset=utf-8;" });
				const a = document.createElement("a");
				a.href = URL.createObjectURL(blob);
				a.download = r.message.filename;
				document.body.appendChild(a);
				a.click();
				a.remove();
			});
		}, __("Worksheets"));

		frm.add_custom_button(__("Upload Worksheets"), () => {
			new frappe.ui.FileUploader({
				allow_multiple: false,
				restrictions: { allowed_file_types: [".csv", "text/csv"] },
				on_success: (file) => {
					fetch(file.file_url)
						.then((res) => res.text())
						.then((text) =>
							frappe.call({
								method: "lab_management.batch_import.upload_worksheets",
								args: { method: frm.doc.name, content: text },
								freeze: true,
								freeze_message: __("Creating worksheets…"),
							})
						)
						.then((r) => {
							if (!r || !r.message) return;
							frappe.msgprint({
								title: __("{0} worksheets created", [r.message.count]),
								message: __(
									"Every one is a draft with its results already calculated. " +
									"They still need authorising, one at a time, by somebody who " +
									"did not run the test.<br><br>{0}",
									[r.message.created.join(", ")]
								),
								indicator: "green",
							});
						});
				},
			});
		}, __("Worksheets"));
	},
});
