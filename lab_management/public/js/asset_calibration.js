// Copyright (c) 2026, ZIKPRO LTD and contributors
// For license information, please see license.txt

// A laboratory instrument -- a compression machine, a balance, a sieve shaker --
// is registered as an Asset so its calibration due date lives in one place
// rather than being retyped onto every worksheet that used it.
//
// Almost none of those instruments arrive through a purchase document in this
// system: they were already on the bench years before anyone installed ERPNext.
// The Asset form has a setting for exactly that, asset_type "Existing Asset",
// and its own toggle_reference_doc() drops the Purchase Receipt / Purchase
// Invoice requirement when it is chosen. What ERPNext does not do is call that
// function when asset_type changes -- it runs on refresh and on the reference
// fields themselves, so picking "Existing Asset" on a new record leaves both
// purchase documents still flagged mandatory and the record cannot be saved at
// all. The laboratory cannot register the instrument it is standing next to.
//
// Re-running ERPNext's own handler on change is the whole fix. We add no rule
// and relax nothing: if a later ERPNext wires this up itself, this simply runs
// a function that was about to run anyway.
frappe.ui.form.on("Asset", {
	asset_type: function (frm) {
		frm.trigger("toggle_reference_doc");
	},
});
