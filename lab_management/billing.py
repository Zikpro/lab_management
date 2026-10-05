# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Billing a laboratory job.

Client work is invoiced on a standard ERPNext Sales Invoice -- there is no
laboratory invoice doctype, and there should not be. An invoice needs taxes,
currency, payment terms, credit notes, ageing and statements, and ERPNext has
all of it already; a private copy would only be a worse one that no standard
report can see.

Each authorised test becomes one line, priced from the billing item on its
test method. Rates, taxes and currency are left to ERPNext's own
set_missing_values, so a customer's price list and tax template apply exactly
as they do anywhere else in the system.
"""

import frappe
from frappe import _
from frappe.utils import nowdate


def billable_worksheets(job):
	"""Authorised tests on this job that nobody has invoiced yet.

	A draft has no certificate, so there is nothing to bill for. An invoice
	that was cancelled releases its tests again -- otherwise a mistaken
	invoice would strand the work permanently.
	"""
	rows = frappe.get_all(
		"Test Worksheet",
		filters={"job": job, "docstatus": 1},
		fields=["name", "test_method", "method_name", "sample", "certificate_no", "sales_invoice"],
		order_by="creation",
	)

	out = []
	for row in rows:
		if row.sales_invoice:
			status = frappe.db.get_value("Sales Invoice", row.sales_invoice, "docstatus")
			if status in (0, 1):
				continue
		out.append(row)
	return out


def make_sales_invoice(job):
	"""Build a draft Sales Invoice for everything billable on a job.

	Not whitelisted: it hands back an unsaved document, so it has not yet run
	the zero-rate check or marked the tests as billed. Exposing it would make
	the reachable endpoint the one that skips both guards.
	"""
	doc = frappe.get_doc("Laboratory Job", job)
	doc.check_permission("read")

	if doc.is_internal:
		frappe.throw(
			_("{0} is internal work. Its tests post as a charge to the project rather than being invoiced.").format(
				frappe.bold(job)
			),
			title=_("Not billable"),
		)

	if not doc.customer:
		frappe.throw(_("This job has no client to invoice."), title=_("No client"))

	worksheets = billable_worksheets(job)
	if not worksheets:
		frappe.throw(
			_("Nothing to invoice on {0}. Only authorised tests can be billed, and these are already invoiced or not yet certified.").format(
				frappe.bold(job)
			),
			title=_("Nothing to invoice"),
		)

	unpriced = [w for w in worksheets if not frappe.db.get_value("Test Method", w.test_method, "result_item")]
	if unpriced:
		# Named rather than skipped: an invoice quietly missing a line is
		# found at the month end, if at all.
		frappe.throw(
			_("These tests have no billing item on their Test Method, so they cannot be priced: {0}").format(
				", ".join(sorted({w.method_name or w.test_method for w in unpriced}))
			),
			title=_("Cannot price every test"),
		)

	invoice = frappe.new_doc("Sales Invoice")
	invoice.customer = doc.customer
	invoice.project = doc.project
	invoice.po_no = doc.customer_po
	invoice.posting_date = nowdate()
	invoice.lab_job = job

	for row in worksheets:
		item = frappe.db.get_value("Test Method", row.test_method, "result_item")
		invoice.append("items", {
			"item_code": item,
			"qty": 1,
			# What the client is paying for, in the terms their certificate uses.
			"description": _("{0} — sample {1}{2}").format(
				row.method_name or row.test_method,
				row.sample,
				_(", certificate {0}").format(row.certificate_no) if row.certificate_no else "",
			),
			"lab_test_worksheet": row.name,
		})

	# A new Sales Invoice starts with the SITE's default currency, and ERPNext only falls back to
	# the company's own when that is blank (party.py: customer's currency, else the one passed,
	# else the company's). On a site whose default currency is not the company's the invoice came
	# out in the wrong currency and ERPNext refused it against the debtors account. Clearing it
	# lets ERPNext choose: the customer's currency if it has one, otherwise the company's.
	invoice.currency = None

	# Rates, taxes and currency are ERPNext's business, not this app's.
	invoice.set_missing_values()
	invoice.run_method("set_taxes")
	return invoice


@frappe.whitelist()
def create_sales_invoice(job):
	"""Create and save the draft, then hand back its name for the desk to open."""
	invoice = make_sales_invoice(job)
	# Rates are fetched during validate, not by set_missing_values, so the
	# invoice has to exist before there is anything to check.
	invoice.insert()
	refuse_zero_rated(invoice)
	link_worksheets(invoice)
	return invoice.name


def refuse_zero_rated(invoice):
	"""A test priced on one price list and invoiced against another comes back
	at zero: ERPNext found no Item Price and left the rate empty.

	That is an invoice billing the client nothing, and it looks exactly like a
	correct invoice until somebody reconciles the month. Refused, naming the
	price list actually used, because that is the part that surprises people --
	the rate was set up, just not where this customer reads it from.
	"""
	unrated = [r for r in invoice.items if not r.rate]
	if not unrated:
		return

	frappe.throw(
		_("No price found on {0} for: {1}. Add an Item Price there, or point this client at the price list these tests are priced on.").format(
			frappe.bold(invoice.selling_price_list or _("the selected price list")),
			", ".join(sorted({r.item_code for r in unrated})),
		),
		title=_("Tests would be invoiced at zero"),
	)


def link_worksheets(invoice):
	"""Mark each test as invoiced, so it cannot be billed a second time."""
	for row in invoice.items:
		if row.get("lab_test_worksheet"):
			frappe.db.set_value(
				"Test Worksheet", row.lab_test_worksheet, "sales_invoice", invoice.name,
				update_modified=False,
			)


def on_sales_invoice_cancel(doc, method=None):
	"""Cancelling an invoice releases its tests to be billed again."""
	for row in doc.items:
		if not row.get("lab_test_worksheet"):
			continue
		if frappe.db.get_value("Test Worksheet", row.lab_test_worksheet, "sales_invoice") == doc.name:
			frappe.db.set_value(
				"Test Worksheet", row.lab_test_worksheet, "sales_invoice", None,
				update_modified=False,
			)
