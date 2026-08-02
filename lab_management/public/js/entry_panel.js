// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

/**
 * The readings panel on a Test Worksheet.
 *
 * A laboratory reads its worksheets with the determinations down the page and
 * the specimens across it. A standard child grid renders the transpose of that,
 * which is why entering an ACV in a grid feels like a downgrade from the
 * spreadsheet. This draws the orientation the technician already knows, writes
 * back into the same child table underneath, and leaves the server as the only
 * thing that decides what a result actually is.
 */

frappe.provide("lab_management");

lab_management.EntryPanel = class EntryPanel {
	constructor(frm, wrapper) {
		this.frm = frm;
		this.wrapper = $(wrapper);
	}

	render() {
		if (!this.frm.doc.test_method || !(this.frm.doc.readings || []).length) {
			this.wrapper.html(
				`<div class="text-muted" style="padding:12px 0">
					${__("Choose a sample and a test method, then save. The determinations for that method will appear here.")}
				</div>`
			);
			return;
		}

		const layout = this.build_layout();
		this.wrapper.html(this.html(layout));
		this.bind(layout);
	}

	/** Group the flat reading rows into determinations by specimen. */
	build_layout() {
		const rows = this.frm.doc.readings || [];
		const order = [];
		const by_code = {};

		rows.forEach((row) => {
			if (!by_code[row.input_code]) {
				by_code[row.input_code] = {
					code: row.input_code,
					label: row.label || row.input_code,
					unit: row.unit || "",
					per_test: !row.specimen_index,
					cells: {},
				};
				order.push(row.input_code);
			}
			by_code[row.input_code].cells[row.specimen_index] = row;
		});

		const specimens = [
			...new Set(rows.filter((r) => r.specimen_index).map((r) => r.specimen_index)),
		].sort((a, b) => a - b);

		const outputs = {};
		const output_order = [];
		(this.frm.doc.outputs || []).forEach((row) => {
			if (!outputs[row.output_code]) {
				outputs[row.output_code] = {
					code: row.output_code,
					label: row.label || row.output_code,
					unit: row.unit || "",
					cells: {},
					verdict: null,
				};
				output_order.push(row.output_code);
			}
			outputs[row.output_code].cells[row.specimen_index] = row.value;
			if (row.verdict) outputs[row.output_code].verdict = row.verdict;
		});

		return {
			determinations: order.map((c) => by_code[c]),
			specimens,
			outputs: output_order.map((c) => outputs[c]),
		};
	}

	html(layout) {
		const { determinations, specimens, outputs } = layout;
		const editable = !this.frm.doc.docstatus;

		const head = specimens
			.map((i) => `<th class="lm-cell">${__("Specimen")} ${i}</th>`)
			.join("");

		const rows = determinations
			.map((d) => {
				const cells = d.per_test
					? `<td class="lm-cell" colspan="${Math.max(specimens.length, 1)}">
							${this.input_html(d.cells[0], editable)}
					   </td>`
					: specimens
							.map((i) => `<td class="lm-cell">${this.input_html(d.cells[i], editable)}</td>`)
							.join("");
				return `<tr>
					<td class="lm-label">${frappe.utils.escape_html(d.label)}
						${d.unit ? `<span class="lm-unit">(${frappe.utils.escape_html(d.unit)})</span>` : ""}</td>
					<td class="lm-sym">${frappe.utils.escape_html(d.code)}</td>
					${cells}
				</tr>`;
			})
			.join("");

		const result_rows = outputs
			.map((o) => {
				const per_test = o.cells[0] !== undefined;
				const cells = per_test
					? `<td class="lm-cell lm-result" colspan="${Math.max(specimens.length, 1)}">
							<span class="lm-big">${this.fmt(o.cells[0])}</span>
							${o.verdict ? this.verdict_html(o.verdict) : ""}
					   </td>`
					: specimens
							.map(
								(i) =>
									`<td class="lm-cell lm-derived">${this.fmt(o.cells[i])}</td>`
							)
							.join("");
				return `<tr class="${per_test ? "lm-row-result" : "lm-row-derived"}">
					<td class="lm-label">${frappe.utils.escape_html(o.label)}
						${o.unit ? `<span class="lm-unit">(${frappe.utils.escape_html(o.unit)})</span>` : ""}</td>
					<td class="lm-sym">${frappe.utils.escape_html(o.code)}</td>
					${cells}
				</tr>`;
			})
			.join("");

		return `
			<div class="lm-panel">
				<div class="lm-note">${__("Determinations down, specimens across — as the laboratory sheet reads.")}</div>
				<div class="lm-scroll">
					<table class="lm-table">
						<thead>
							<tr>
								<th class="lm-label">${__("Determination")}</th>
								<th class="lm-sym">${__("Sym")}</th>
								${head || `<th class="lm-cell">${__("Value")}</th>`}
							</tr>
						</thead>
						<tbody>
							${rows}
							${result_rows}
						</tbody>
					</table>
				</div>
			</div>`;
	}

	input_html(row, editable) {
		if (!row) return "";
		// An untaken reading is stored as 0; showing that 0 would invite the
		// technician to believe the determination was already done.
		const taken = row.has_value || row.value;
		const value = taken ? row.value : "";
		if (!editable) {
			return `<span class="lm-static">${taken ? this.fmt(row.value) : "—"}</span>`;
		}
		return `<input type="number" step="any" class="lm-input"
			data-name="${row.name}" value="${value}"
			aria-label="${frappe.utils.escape_html(row.label || row.input_code)}">`;
	}

	verdict_html(verdict) {
		const pass = /comply|pass/i.test(verdict) && !/not/i.test(verdict);
		return `<span class="lm-verdict ${pass ? "lm-pass" : "lm-fail"}">${frappe.utils.escape_html(
			verdict
		)}</span>`;
	}

	fmt(value) {
		return value === null || value === undefined ? "—" : value;
	}

	bind() {
		this.wrapper.find(".lm-input").on("change", (event) => {
			const el = $(event.currentTarget);
			const raw = el.val();
			const row = frappe.get_doc("Test Reading", el.attr("data-name"));
			if (!row) return;

			// Writing through the model keeps the child table and this panel the
			// same thing rather than two views that can drift apart.
			const blank = raw === "";

			// A Float column cannot store null, so a reading left blank comes
			// back from the database as 0 -- the same as a measured zero. The
			// fact of entry is recorded alongside the number so a determination
			// nobody performed can never be mistaken for one that read zero.
			frappe.model.set_value(row.doctype, row.name, "has_value", blank ? 0 : 1);
			frappe.model.set_value(row.doctype, row.name, "value", blank ? null : flt(raw));
		});
	}
};
