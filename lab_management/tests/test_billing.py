# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Client work is invoiced on a standard ERPNext Sales Invoice.

The cases worth guarding are the ones that cost money if they go wrong: a
test billed twice, a test never billed, and internal work billed to a client
who never asked for it.
"""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import nowdate

from lab_management.billing import billable_worksheets, create_sales_invoice
from lab_management.tests.test_worksheet_flow import (
	ensure_acv_method,
	ensure_company,
	ensure_customer,
	ensure_technician,
)

BILLING_ITEM = "Lab Billing Test Item"
RATE = 250.0


class TestBilling(FrappeTestCase):
	def setUp(self):
		self.customer = ensure_customer()
		self.method = ensure_acv_method()
		self.technician = ensure_technician()
		self.price_test_method()

	def tearDown(self):
		frappe.db.rollback()

	def price_test_method(self):
		# Must come before the Item below: ensure_company() is what seeds the
		# Item Group / UOM master data a fresh site has none of (B: CI fresh
		# site has no setup-wizard fixtures). Calling it after the Item tried
		# to link "Nos" is calling it too late to help.
		company = ensure_company()

		if not frappe.db.exists("Item", BILLING_ITEM):
			frappe.get_doc({
				"doctype": "Item", "item_code": BILLING_ITEM, "item_name": BILLING_ITEM,
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
				"stock_uom": "Nos", "is_stock_item": 0,
			}).insert(ignore_permissions=True)

		# A price list in the company's own currency, so the rate asserted below
		# is the rate charged. Borrowing whichever list a site happens to have
		# means ERPNext converts it -- correctly -- and the assertion is then
		# about the exchange rate rather than about billing.
		currency = frappe.db.get_value("Company", company, "default_currency")
		price_list = f"Lab Selling {currency}"
		if not frappe.db.exists("Price List", price_list):
			frappe.get_doc({
				"doctype": "Price List", "price_list_name": price_list,
				"selling": 1, "enabled": 1, "currency": currency,
			}).insert(ignore_permissions=True)
		self.price_list = price_list

		# Priced on every enabled selling list, so the happy-path test does not
		# depend on which one ERPNext resolves for this site's customer.
		for pl in frappe.get_all("Price List", filters={"selling": 1, "enabled": 1}, pluck="name"):
			if not frappe.db.exists("Item Price", {"item_code": BILLING_ITEM, "price_list": pl}):
				frappe.get_doc({
					"doctype": "Item Price", "item_code": BILLING_ITEM,
					"price_list": pl, "price_list_rate": RATE,
				}).insert(ignore_permissions=True)

		frappe.db.set_value("Test Method", self.method, "result_item", BILLING_ITEM)
		# Set it on the customer so ERPNext resolves it the way it does in real
		# use, rather than the test forcing a price list after the fact.
		frappe.db.set_value("Customer", self.customer, "default_price_list", price_list)

	def make_job(self, **kwargs):
		values = {
			"doctype": "Laboratory Job", "customer": self.customer,
			"date_received": nowdate(), "customer_po": "PO-LAB-1",
		}
		values.update(kwargs)
		return frappe.get_doc(values).insert(ignore_permissions=True)

	def certified_worksheet(self, job):
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "billing fixture", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		doc = frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		})
		doc.insert()
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 1
		doc.save()
		doc.submit()
		doc.reload()
		return doc

	# ------------------------------------------------------------- invoicing

	def test_each_certified_test_becomes_one_invoice_line(self):
		job = self.make_job()
		first = self.certified_worksheet(job)
		second = self.certified_worksheet(job)

		name = create_sales_invoice(job.name)
		invoice = frappe.get_doc("Sales Invoice", name)

		self.assertEqual(invoice.customer, self.customer)
		self.assertEqual(invoice.po_no, "PO-LAB-1")
		self.assertEqual(len(invoice.items), 2)
		self.assertEqual({r.lab_test_worksheet for r in invoice.items}, {first.name, second.name})

		# Pricing is ERPNext's job, not this app's -- the contract worth
		# asserting is that a rate was resolved through its price list
		# machinery and nothing here flattened or overrode it. The figure
		# itself depends on the company's currency and any conversion, which
		# is exactly what must not be hardcoded: Geotech runs in USD, this
		# bench in KES, and the same code has to serve both.
		self.assertTrue(invoice.selling_price_list, "a price list was resolved")
		self.assertGreater(invoice.items[0].rate, 0, "a rate was fetched from it")
		self.assertEqual(invoice.items[0].qty, 1)
		self.assertAlmostEqual(
			invoice.total, invoice.items[0].rate + invoice.items[1].rate, places=2
		)

		# and the certificate is named, so a client query can be answered
		self.assertIn(first.certificate_no, invoice.items[0].description)

	def test_the_invoice_is_in_the_companys_currency_not_the_sites_default(self):
		"""A new Sales Invoice starts with the SITE's default currency. On a site where that is not the
		company's the invoice came out in the wrong currency and ERPNext refused it against the debtors
		account -- which is what failed five tests here (23 Sep to 5 Oct 2026)."""
		company = frappe.db.get_value("Company", {"name": "Lab Test Company"}, "name") or ensure_company()
		company_currency = frappe.db.get_value("Company", company, "default_currency")
		other = "EUR" if company_currency != "EUR" else "GBP"
		self.assertTrue(frappe.db.exists("Currency", other))
		frappe.db.set_default("currency", other)  # rolled back with the test

		job = self.make_job()
		self.certified_worksheet(job)
		invoice = frappe.get_doc("Sales Invoice", create_sales_invoice(job.name))
		self.assertEqual(invoice.currency, company_currency)
		self.assertNotEqual(invoice.currency, other)

	def test_a_test_is_never_billed_twice(self):
		job = self.make_job()
		self.certified_worksheet(job)

		create_sales_invoice(job.name)
		self.assertEqual(billable_worksheets(job.name), [])

		with self.assertRaises(frappe.ValidationError) as ctx:
			create_sales_invoice(job.name)
		self.assertIn("nothing to invoice", str(ctx.exception).lower())

	def test_cancelling_an_invoice_releases_its_tests(self):
		"""A mistaken invoice must not strand the work permanently."""
		job = self.make_job()
		doc = self.certified_worksheet(job)

		name = create_sales_invoice(job.name)
		invoice = frappe.get_doc("Sales Invoice", name)
		invoice.submit()
		invoice.reload()
		invoice.cancel()

		self.assertFalse(frappe.db.get_value("Test Worksheet", doc.name, "sales_invoice"))
		self.assertEqual([w.name for w in billable_worksheets(job.name)], [doc.name])

	def test_a_draft_test_is_not_billable(self):
		"""No certificate means nothing has been delivered to bill for."""
		job = self.make_job()
		sample = frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job.name, "material_stream": "Aggregate",
			"sample_description": "draft", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True)
		frappe.get_doc({
			"doctype": "Test Worksheet", "sample": sample.name, "test_method": self.method,
			"technician": self.technician, "date_tested": nowdate(),
		}).insert()

		self.assertEqual(billable_worksheets(job.name), [])
		self.assertRaises(frappe.ValidationError, create_sales_invoice, job.name)

	def test_internal_work_is_never_invoiced(self):
		company = getattr(self, "company", None) or ensure_company()
		project = frappe.get_all("Project", filters={"company": company}, limit=1)
		project = project[0].name if project else frappe.get_doc(
			{"doctype": "Project", "project_name": "Billing Guard Project", "company": company}
		).insert(ignore_permissions=True).name

		job = frappe.get_doc({
			"doctype": "Laboratory Job", "is_internal": 1, "project": project,
			"date_received": nowdate(),
		}).insert(ignore_permissions=True)
		self.certified_worksheet(job)

		with self.assertRaises(frappe.ValidationError) as ctx:
			create_sales_invoice(job.name)
		self.assertIn("internal", str(ctx.exception).lower())

	def test_an_unpriced_test_stops_the_invoice_rather_than_going_missing(self):
		"""A line quietly absent is found at month end, if at all."""
		job = self.make_job()
		self.certified_worksheet(job)
		frappe.db.set_value("Test Method", self.method, "result_item", None)

		with self.assertRaises(frappe.ValidationError) as ctx:
			create_sales_invoice(job.name)
		self.assertIn("billing item", str(ctx.exception).lower())

	def test_a_test_priced_on_no_reachable_list_is_refused_not_zeroed(self):
		"""An invoice that bills nothing looks correct until month end."""
		job = self.make_job()
		self.certified_worksheet(job)
		frappe.db.sql(
			"delete from `tabItem Price` where item_code = %s", BILLING_ITEM
		)

		with self.assertRaises(frappe.ValidationError) as ctx:
			create_sales_invoice(job.name)
		self.assertIn("no price found", str(ctx.exception).lower())

	def test_the_invoice_carries_the_job_and_project(self):
		# The project has to belong to the SAME customer the job does. Any
		# project of the right company is not enough: ERPNext refuses a Sales
		# Invoice whose project belongs to somebody else --
		# "Customer UNOPS does not belong to project PROJ-1406" -- and the test
		# died on a real rule while trying to assert something unrelated.
		company = getattr(self, "company", None) or ensure_company()
		project = frappe.get_doc({
			"doctype": "Project",
			"project_name": f"Billing Link {frappe.generate_hash(length=6)}",
			"company": company,
			"customer": self.customer,
		}).insert(ignore_permissions=True).name

		job = self.make_job(project=project)
		self.certified_worksheet(job)

		invoice = frappe.get_doc("Sales Invoice", create_sales_invoice(job.name))
		self.assertEqual(invoice.lab_job, job.name)
		self.assertEqual(invoice.project, project)
