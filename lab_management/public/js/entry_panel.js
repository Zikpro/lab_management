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
		this.wrapper.html(this.html(layout) + (this.frm.doc.docstatus ? "" : this.hint_html()));
		this.bind(layout);
		this.draw_charts(layout);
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
				<div class="lm-charts"></div>
			</div>`;
	}

	/**
	 * Two pictures of the same numbers, drawn under the sheet.
	 *
	 * Asked for by the client, and deliberately kept to two. A laboratory looks
	 * at a set of results and asks two questions before anything else: did the
	 * specimens agree with each other, and how close did we come to the limit.
	 * Everything else -- trends across jobs, control charts, comparisons
	 * between technicians -- is a report, not a worksheet, and belongs
	 * somewhere a person can choose the period.
	 *
	 * Both charts draw only when they would say something. A single specimen
	 * has nothing to agree with, and a method with no acceptance criteria has
	 * no limit to come close to.
	 */
	draw_charts(layout) {
		const target = this.wrapper.find(".lm-charts").empty();
		if (!target.length || typeof frappe.Chart === "undefined") return;
		if (this.frm.is_new()) return;

		// Ask the server which limits actually govern. The method snapshot is
		// only the fallback: a specification on the job overrides it, and the
		// verdict has always been decided that way -- so reading the snapshot
		// drew one number as "the limit" beside a verdict decided by another.
		frappe
			.call({
				method: "lab_management.lab_management.doctype.test_worksheet.test_worksheet.governing_limits",
				args: { worksheet: this.frm.doc.name },
			})
			.then((r) => this.paint(target, layout, this.by_code(r && r.message)));
	}

	by_code(rules) {
		const out = {};
		(rules || []).forEach((r) => {
			out[r.output_code] = r;
		});
		return out;
	}

	paint(target, layout, limits) {
		target.empty();
		let drawn = 0;
		drawn += this.chart_by_specimen(target, layout, limits) ? 1 : 0;
		drawn += this.chart_against_limit(target, layout, limits) ? 1 : 0;
		if (!drawn) target.hide();
		else target.show();
	}

	/**
	 * Did the specimens agree?
	 *
	 * One bar per specimen, with the mean drawn across them. A specimen sitting
	 * away from the others is the thing a technician is meant to notice before
	 * the result is reported, and on a table of numbers it is easy to miss.
	 */
	chart_by_specimen(target, layout, limits) {
		const { specimens, outputs } = layout;
		if (specimens.length < 2) return false;

		const per_specimen = outputs.filter((o) =>
			specimens.some((i) => this.numeric(o.cells[i]) !== null)
		);
		if (!per_specimen.length) return false;

		const o = per_specimen[0];
		const values = specimens.map((i) => this.numeric(o.cells[i]));
		const present = values.filter((v) => v !== null);
		if (present.length < 2) return false;

		const mean = present.reduce((a, b) => a + b, 0) / present.length;
		const datasets = [
			{
				name: o.label,
				chartType: "bar",
				values: values.map((v) => (v === null ? 0 : v)),
			},
			this.flat_line(__("Mean"), mean, specimens.length),
		];
		this.limit_lines(limits[o.code], specimens.length).forEach((d) => datasets.push(d));

		const node = $('<div class="lm-chart"></div>').appendTo(target).get(0);
		new frappe.Chart(node, {
			title: __("{0} by specimen", [o.label]) + (o.unit ? ` (${o.unit})` : ""),
			type: "axis-mixed",
			height: 240,
			animate: 0,
			// bar, mean, then the limits -- the limits red, because that is the
			// line the result is not supposed to cross.
			colors: ["#4a6fa5", "#2e7d5b", "#c0392b", "#c0392b"],
			axisOptions: { xIsSeries: 0 },
			data: {
				labels: specimens.map((i) => `${__("Specimen")} ${i}`),
				datasets: datasets,
			},
		});
		return true;
	}

	/**
	 * How close did we come to failing?
	 *
	 * Reported results are drawn as a percentage of their own limit, with a
	 * line at 100. Percentages because the outputs of one method rarely share a
	 * unit -- a strength in megapascals and a moisture content in percent
	 * cannot honestly share an axis -- and because "eighty per cent of the
	 * limit" is the sentence a client actually asks for.
	 */
	chart_against_limit(target, layout, limits) {
		const rows = [];
		layout.outputs.forEach((o) => {
			const a = limits[o.code];
			const value = this.numeric(o.cells[0]);
			if (!a || value === null) return;
			const bound = a.operator === ">=" ? a.min_value : a.max_value;
			if (!bound) return;
			// Against a minimum, a bigger number is safer, so the ratio inverts:
			// both charts then read the same way -- under 100 is inside the limit.
			const used = a.operator === ">=" ? (bound / value) * 100 : (value / bound) * 100;
			rows.push({ label: o.label, used: Math.round(used * 10) / 10 });
		});
		if (!rows.length) return false;

		const node = $('<div class="lm-chart"></div>').appendTo(target).get(0);
		new frappe.Chart(node, {
			title: __("Result as a percentage of the limit"),
			type: "axis-mixed",
			height: 240,
			animate: 0,
			colors: [rows.some((r) => r.used > 100) ? "#c0392b" : "#2e7d5b", "#8d99a6"],
			data: {
				labels: rows.map((r) => r.label),
				datasets: [
					{ name: __("% of limit"), chartType: "bar", values: rows.map((r) => r.used) },
					this.flat_line(__("Limit"), 100, rows.length),
				],
			},
		});
		return true;
	}

	/**
	 * A limit drawn as a flat line rather than a marker.
	 *
	 * frappe-charts scales the y-axis from the DATASETS alone and clips a
	 * yMarker that falls outside it -- silently. A result at 78% of its limit
	 * gave an axis topping out at 80, so the limit line at 100 was drawn off
	 * the top of the chart and simply never appeared. Verified in a browser:
	 * the marker produced no text node at all. A flat dataset forces the axis
	 * to include the limit, which is the one thing the chart exists to show.
	 */
	flat_line(name, value, length) {
		return { name: name, chartType: "line", values: new Array(length).fill(value) };
	}

	/** The acceptance criteria as lines on an axis, in the output's own unit. */
	limit_lines(acceptance, length) {
		if (!acceptance) return [];
		const out = [];
		if (acceptance.operator !== ">=" && acceptance.max_value) {
			out.push(this.flat_line(__("Max"), acceptance.max_value, length));
		}
		if (acceptance.operator !== "<=" && acceptance.min_value) {
			out.push(this.flat_line(__("Min"), acceptance.min_value, length));
		}
		return out;
	}

	numeric(value) {
		if (value === null || value === undefined || value === "") return null;
		const n = Number(value);
		return isNaN(n) ? null : n;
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

	hint_html() {
		// Discoverability. Paste works whether or not this line is here, and
		// without it nobody finds out -- the panel looks like a form, and
		// nobody tries pasting a block into a form.
		return `<div class="text-muted" style="font-size:11px;padding:6px 0 0">
			${__("Tip: copy a block of readings from your spreadsheet and paste it into any cell — it fills across the specimens and down the determinations.")}
		</div>`;
	}

	fmt(value) {
		return value === null || value === undefined ? "—" : value;
	}

	/**
	 * Paste a block of readings straight in from a spreadsheet.
	 *
	 * A technician does not read forty determinations off a screen and type
	 * them one at a time. The instrument writes a file, the file opens in
	 * Excel, and the block gets copied. Typing it again is where the
	 * transcription errors come from, and it is the slowest part of the day.
	 *
	 * Frappe's Data Import is the wrong tool here: it creates DOCUMENTS, and
	 * these rows already exist -- the method decided how many determinations
	 * and how many specimens before the technician touched anything. There is
	 * nothing to import, only values to place.
	 *
	 * So paste lands in the panel, in the orientation already on screen:
	 * tab-separated columns go across the specimens, newlines go down the
	 * determinations, starting at whichever cell has focus. Values are written
	 * through the same model call as typing, so the formula, the acceptance
	 * criteria and the has_value rule all behave identically. Nothing is
	 * accepted that typing would not accept.
	 */
	paste_block(start_input, text) {
		const grid = [];
		this.wrapper.find("tr").each(function () {
			const row = $(this).find(".lm-input").toArray();
			if (row.length) grid.push(row);
		});

		let origin = null;
		grid.forEach((row, r) => {
			const c = row.indexOf(start_input);
			if (c !== -1) origin = [r, c];
		});
		if (!origin) return 0;

		const block = text
			.replace(/\r/g, "")
			.split("\n")
			.filter((line, i, all) => line !== "" || i < all.length - 1)
			.map((line) => line.split("\t"));

		let placed = 0;
		block.forEach((cells, dr) => {
			cells.forEach((raw, dc) => {
				const target = (grid[origin[0] + dr] || [])[origin[1] + dc];
				if (!target) return;
				const value = (raw || "").trim();
				// A blank cell in the pasted block is left alone rather than
				// wiping a reading somebody has already entered.
				if (value === "") return;
				$(target).val(value).trigger("change");
				placed += 1;
			});
		});
		return placed;
	}

	bind() {
		this.wrapper.find(".lm-input").on("paste", (event) => {
			const clipboard = (event.originalEvent || event).clipboardData;
			if (!clipboard) return;
			const text = clipboard.getData("text/plain") || "";
			// One value pasted into one cell is an ordinary paste; let the
			// browser do it.
			if (!text.includes("\t") && !text.includes("\n")) return;

			event.preventDefault();
			const placed = this.paste_block(event.currentTarget, text);
			if (placed) {
				frappe.show_alert({
					message: __("{0} readings pasted", [placed]),
					indicator: "green",
				});
			}
		});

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
