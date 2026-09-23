# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The path a real sample takes: received, tested, calculated, authorised."""

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, getdate, nowdate


def ensure_erpnext_fixtures():
	"""Item Group, UOM, Warehouse Type, Customer Group, Territory, and the
	Standard Buying/Selling price lists -- what ERPNext's setup wizard seeds,
	split across `install_fixtures.install()` (the master data) and
	`install_defaults()` (price lists, which need a `currency` nobody has
	supplied outside the wizard, so created directly here instead of calling
	that function).

	`bench install-app erpnext` alone does NOT run any of this; only the
	setup wizard does. On this bench's shared site it ran years ago by hand,
	so every test assuming e.g. an Item Group with `is_group=0` exists, or a
	selling Price List, was actually depending on that, invisibly. A CI job
	installs erpnext and stops there. Idempotent -- both calls are exactly
	what a real setup wizard run performs, so repeating them is the same as
	completing setup once.
	"""
	# Checked by TWO markers, not one: each FrappeTestCase test rolls its own
	# transaction back at tearDown, and a test that only calls ensure_company()
	# without going through billing/pricing can leave Item Group seeded while
	# UOM never got far enough to be committed by that particular run. A
	# single marker then reads "done" for the next test while "Nos" is
	# genuinely absent, and Item creation dies on a Link it should have had.
	if not (frappe.db.exists("Item Group", {"is_group": 0}) and frappe.db.exists("UOM", "Nos")):
		from erpnext.setup.setup_wizard.operations.install_fixtures import install

		# install(country=None) crashes: get_preset_records() does
		# `country.replace(...)` unconditionally for the territory it seeds
		# named after the country. A real setup wizard run always supplies one.
		install(country="United Kingdom")

	# Global Defaults.default_currency ships hardcoded to INR (its own DocField
	# default). `billing.py` never sets an invoice's price list or currency
	# itself -- deliberately, "rates, taxes and currency are ERPNext's
	# business, not this app's" -- so `set_missing_values()` resolves both
	# from whatever the site's own settings say. Left unset, that is INR,
	# and a Sales Invoice against a USD receivable account then refuses to
	# post: "Party Account ... currency (USD) and document currency (INR)
	# should be same". This is exactly the gap already logged against the
	# shared dev bench (`project_lab_management_deliverables_16aug`) as
	# Kamran's call, not a defect -- setting it here is scoped to what THIS
	# fresh site needs to run its own tests, not a change to any app default.
	if frappe.db.get_single_value("Global Defaults", "default_currency") != "USD":
		frappe.db.set_single_value("Global Defaults", "default_currency", "USD")
	if frappe.db.get_single_value("Selling Settings", "selling_price_list") != "Standard Selling":
		frappe.db.set_single_value("Selling Settings", "selling_price_list", "Standard Selling")
	frappe.clear_cache()

	if not frappe.db.exists("Price List", {"selling": 1}):
		frappe.get_doc({
			"doctype": "Price List", "price_list_name": "Standard Selling",
			"enabled": 1, "selling": 1, "currency": "USD",
		}).insert(ignore_permissions=True)
	if not frappe.db.exists("Price List", {"buying": 1}):
		frappe.get_doc({
			"doctype": "Price List", "price_list_name": "Standard Buying",
			"enabled": 1, "buying": 1, "currency": "USD",
		}).insert(ignore_permissions=True)

	# Also setup-wizard-only: no Fiscal Year at all means every GL posting
	# (a Journal Entry, an invoice) throws FiscalYearError regardless of how
	# correct everything else is. A Fiscal Year cannot span more than a
	# year, so this covers whatever calendar year the suite happens to run
	# in rather than a fixed range that eventually goes stale.
	if not frappe.db.exists(
		"Fiscal Year", {"year_start_date": ["<=", nowdate()], "year_end_date": [">=", nowdate()]}
	):
		year = getdate(nowdate()).year
		frappe.get_doc({
			"doctype": "Fiscal Year", "year": f"Lab Test {year}",
			"year_start_date": f"{year}-01-01", "year_end_date": f"{year}-12-31",
		}).insert(ignore_permissions=True)


def ensure_company():
	"""A Company the tests can post against.

	ERPNext ships Country and Currency as fixtures, but never creates a
	Company -- that is deliberately left to the setup wizard. `bench
	run-tests` locally runs each app's `before_tests` hook, which on this
	bench's shared site finds one already there from years of manual use, so
	this gap was invisible. CI does not run `before_tests` at all (B158) and
	starts every job on a genuinely bare site, where `frappe.get_all
	("Company", limit=1)[0]` is an IndexError and everything downstream --
	Projects, invoices, Journal Entries, chart of accounts lookups -- has
	nowhere to post. Creating one here also gives every test its chart of
	accounts, since Company.insert() builds the standard CoA by default.

	Checked and created by a FIXED NAME, not `frappe.db.get_default
	("company")`: each FrappeTestCase test runs in its own rolled-back
	transaction, so a Company one test creates is gone by the time the next
	test runs -- but a cached default read earlier in the same worker process
	can still answer with its name, producing `LinkValidationError: Could not
	find Company` instead of creating a fresh one. Checking existence by name
	is not fooled by a stale cache the way a cached default read is.

	The default IS set here, though, every call -- ERPNext code that does not
	take a company argument (`get_party_account` building a Sales Invoice
	from this app's own `billing.py`, among others) falls back to
	`frappe.defaults`. Refreshing it on every call, not only at creation,
	keeps it correct inside each test's own rolled-back transaction rather
	than depending on a cached value surviving from one that already ran.
	"""
	# ERPNext's own `get_company_currency()` (erpnext/__init__.py) caches its
	# answer in `frappe.flags.company_currency`, a plain process-level dict
	# neither `frappe.db.rollback()` nor `frappe.clear_cache()` touches. The
	# first test in a worker to ask about "Lab Test Company" before its
	# Company row exists caches None against that name forever, and every
	# later test -- even ones where the Company genuinely exists this time --
	# gets told the company has no currency, which is how a USD company ends
	# up building an invoice in INR. Reset it every call.
	frappe.flags.company_currency = {}

	name = "Lab Test Company"
	if frappe.db.exists("Company", name):
		frappe.db.set_default("company", name)
		return name
	existing = frappe.db.get_value("Company", {}, "name")
	if existing:
		frappe.db.set_default("company", existing)
		return existing
	ensure_erpnext_fixtures()
	company = frappe.get_doc({
		"doctype": "Company",
		"company_name": name,
		"abbr": "LTC",
		"default_currency": "USD",
		"country": "United Kingdom",
	}).insert(ignore_permissions=True)
	frappe.db.set_default("company", company.name)
	return company.name


def ensure_customer(name="UNOPS"):
	if not frappe.db.exists("Customer", name):
		ensure_erpnext_fixtures()
		frappe.get_doc(
			{
				"doctype": "Customer",
				"customer_name": name,
				"customer_group": frappe.db.get_value("Customer Group", {"is_group": 0}, "name"),
				"territory": frappe.db.get_value("Territory", {"is_group": 0}, "name"),
			}
		).insert(ignore_permissions=True)
	return name


def ensure_technician(email="lab.technician@example.com"):
	"""A real technician, distinct from whoever authorises.

	The worksheet refuses to let one person both run a test and sign it off,
	so a test that used Administrator for both would be asserting against a
	situation the laboratory is not allowed to be in.
	"""
	if not frappe.db.exists("User", email):
		user = frappe.get_doc({
			"doctype": "User", "email": email, "first_name": "Lab", "last_name": "Technician",
			"send_welcome_email": 0,
		}).insert(ignore_permissions=True)
		user.append("roles", {"role": "Lab Technician"})
		user.save(ignore_permissions=True)
	return email


def ensure_acv_method():
	"""The Aggregate Crushing Value method, approved, as a Lab Manager would leave it."""
	existing = frappe.db.get_value("Test Method", {"test_name": "ACV Flow Fixture", "docstatus": 1})
	if existing:
		return existing

	method = frappe.get_doc(
		{
			"doctype": "Test Method",
			"test_name": "ACV Flow Fixture",
			"standard": "BS 812-110 : 1990",
			"material_stream": "Aggregate",
			"shape": "Scalar",
			"specimen_count": 2,
			"inputs": [
				{"input_code": "m1", "label": "Mass of original test specimen", "unit": "g",
				 "scope": "Per Specimen", "reqd": 1},
				{"input_code": "m2", "label": "Mass passing 2.36 mm sieve", "unit": "g",
				 "scope": "Per Specimen", "reqd": 1},
			],
			"formulas": [
				{"output_code": "acv", "label": "Aggregate Crushing Value", "expression": "m2 / m1 * 100",
				 "scope": "Per Specimen", "unit": "%", "precision_places": 2, "is_reported": 1},
				{"output_code": "acv_avg", "label": "Average ACV", "expression": "avg(acv)",
				 "scope": "Per Test", "unit": "%", "precision_places": 2, "is_reported": 1},
			],
			"acceptance": [
				{"output_code": "acv_avg", "operator": "<=", "max_value": 30,
				 "spec_reference": "BS 812-110", "remark_on_pass": "Comply",
				 "remark_on_fail": "Does not comply"}
			],
		}
	).insert(ignore_permissions=True)
	method.submit()
	return method.name


class TestWorksheetFlow(FrappeTestCase):
	def setUp(self):
		self.customer = ensure_customer()
		self.method = ensure_acv_method()
		self.technician = ensure_technician()

		self.job = frappe.get_doc(
			{
				"doctype": "Laboratory Job",
				"customer": self.customer,
				"date_received": nowdate(),
				"site_location": "Warsheikh",
				"contractor": "Aglool Limited and Max&Partners Ltd",
			}
		).insert(ignore_permissions=True)

		self.sample = frappe.get_doc(
			{
				"doctype": "Laboratory Sample",
				"job": self.job.name,
				"material_stream": "Aggregate",
				"sample_description": "Crushed stone",
				"size_fraction": "14-10 mm",
				"date_sampled": add_days(nowdate(), -2),
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def make_worksheet(self, **kwargs):
		values = {
			"doctype": "Test Worksheet",
			"sample": self.sample.name,
			"test_method": self.method,
			"technician": self.technician,
			"date_tested": nowdate(),
		}
		values.update(kwargs)
		return frappe.get_doc(values)

	def fill(self, doc, values):
		"""values: {specimen_index: {code: value}} -- writes as the entry panel does"""
		for row in doc.readings:
			value = values.get(row.specimen_index, {}).get(row.input_code)
			row.value = value
			row.has_value = 0 if value is None else 1

	def test_readings_are_laid_out_from_the_method(self):
		doc = self.make_worksheet().insert()

		# two determinations across two specimens
		self.assertEqual(len(doc.readings), 4)
		self.assertEqual({r.specimen_index for r in doc.readings}, {1, 2})
		# and each row carries the wording the technician will read
		labels = {r.label for r in doc.readings}
		self.assertIn("Mass of original test specimen", labels)

	def test_the_method_is_snapshotted_onto_the_worksheet(self):
		doc = self.make_worksheet().insert()
		self.assertEqual(doc.method_name, "ACV Flow Fixture")
		self.assertEqual(doc.method_standard, "BS 812-110 : 1990")
		self.assertEqual(doc.method_version, self.method)
		self.assertTrue(doc.method_snapshot)

	def test_results_are_calculated_on_save(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()

		by_code = {(o.specimen_index, o.output_code): o.value for o in doc.outputs}
		self.assertEqual(by_code[(1, "acv")], 29.88)
		self.assertEqual(by_code[(2, "acv")], 29.02)
		self.assertEqual(by_code[(0, "acv_avg")], 29.45)
		self.assertEqual(doc.overall_verdict, "Comply")

	def test_a_soil_method_cannot_be_run_on_an_aggregate_sample(self):
		soil = frappe.get_doc(
			{
				"doctype": "Test Method",
				"test_name": "Soil Fixture",
				"standard": "n/a",
				"material_stream": "Soil",
				"shape": "Scalar",
				"inputs": [{"input_code": "a", "label": "a", "scope": "Per Specimen", "reqd": 1}],
				"formulas": [{"output_code": "b", "label": "b", "expression": "a * 2",
							  "scope": "Per Specimen", "precision_places": 2}],
			}
		).insert(ignore_permissions=True)
		soil.submit()

		doc = self.make_worksheet(test_method=soil.name)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_an_unapproved_method_cannot_be_used(self):
		draft = frappe.get_doc(
			{
				"doctype": "Test Method",
				"test_name": "Draft Fixture",
				"standard": "n/a",
				"material_stream": "Aggregate",
				"shape": "Scalar",
				"inputs": [{"input_code": "a", "label": "a", "scope": "Per Specimen", "reqd": 1}],
				"formulas": [{"output_code": "b", "label": "b", "expression": "a * 2",
							  "scope": "Per Specimen", "precision_places": 2}],
			}
		).insert(ignore_permissions=True)

		doc = self.make_worksheet(test_method=draft.name)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_a_worksheet_with_missing_readings_cannot_be_authorised(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5}})  # m2 left blank
		doc.save()
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_authorising_issues_a_numbered_certificate(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.submit()
		doc.reload()

		self.assertTrue(doc.certificate_no)
		self.assertEqual(doc.certificate_revision, 0)
		self.assertTrue(doc.issued_on)
		self.assertEqual(doc.authorised_by, "Administrator")
		self.assertNotEqual(doc.authorised_by, doc.technician, "signed by a second pair of eyes")

	def test_a_correction_issues_the_next_revision_not_a_new_certificate(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.submit()
		doc.reload()
		original_number = doc.certificate_no

		doc.cancel()
		amended = frappe.copy_doc(doc)
		# a corrected reading
		amended.amended_from = doc.name
		amended.docstatus = 0
		amended.insert()
		self.fill(amended, {1: {"m1": 2307.5, "m2": 700.0}, 2: {"m1": 2322.4, "m2": 673.9}})
		amended.save()
		amended.submit()
		amended.reload()

		self.assertEqual(amended.certificate_no, original_number)
		self.assertEqual(amended.certificate_revision, 1)

	def test_amending_the_same_cancelled_worksheet_twice_is_refused_cleanly(self):
		# B160: Frappe names an amendment `<name>-1` and only increments when
		# the thing being amended is itself an amendment. Reopening the
		# ORIGINAL cancelled worksheet (not the amendment already made from
		# it) and amending again asks for `<name>-1` a second time, which is
		# a raw DuplicateEntryError without the guard in validate().
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.submit()
		doc.reload()
		original_name = doc.name

		doc.cancel()
		first_amend = frappe.copy_doc(doc)
		first_amend.amended_from = doc.name
		first_amend.docstatus = 0
		first_amend.insert()

		second_amend = frappe.copy_doc(doc)
		second_amend.amended_from = original_name
		second_amend.docstatus = 0
		with self.assertRaises(frappe.ValidationError):
			second_amend.insert()

	# ------------------------------------------------- a reading nobody took
	#
	# The value column is a Float, and a Float column cannot hold null, so a
	# determination that was never performed is stored as 0.000000000 -- the
	# same bytes as a measured zero. Before has_value existed, a worksheet
	# saved blank and reopened the next day passed the completeness check and
	# issued a numbered certificate on readings nobody had taken.

	def test_a_worksheet_saved_blank_cannot_be_submitted_after_reloading(self):
		doc = self.make_worksheet()
		doc.insert()
		doc.save()
		name = doc.name
		frappe.db.commit()

		# the technician comes back to it later: values now read 0.0, not None
		reopened = frappe.get_doc("Test Worksheet", name)
		self.assertTrue(all(r.value == 0.0 for r in reopened.readings))

		with self.assertRaises(frappe.ValidationError):
			reopened.submit()

		# submit() sets docstatus in memory before it validates, so the refusal
		# has to be read from the database rather than from the object
		self.assertEqual(frappe.db.get_value("Test Worksheet", name, "docstatus"), 0)
		self.assertFalse(frappe.db.get_value("Test Worksheet", name, "certificate_no"))

	def test_an_untaken_reading_is_left_out_of_the_calculation(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {}})
		doc.save()
		doc.reload()

		# specimen 2 was never read, so it contributes no result and does not
		# drag the average down with a phantom zero
		per_specimen = {o.specimen_index for o in doc.outputs if o.specimen_index}
		self.assertEqual(per_specimen, {1})

	def test_a_genuine_zero_is_a_reading_and_not_a_blank(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 0.0}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.reload()

		row = next(r for r in doc.readings if r.specimen_index == 1 and r.input_code == "m2")
		self.assertTrue(row.has_value)
		# and it computes rather than being skipped
		acv = next(
			o.value for o in doc.outputs if o.specimen_index == 1 and o.output_code == "acv"
		)
		self.assertEqual(acv, 0.0)

	def test_readings_written_without_the_flag_are_still_honoured(self):
		"""Rows from the API, or from a site older than the flag."""
		doc = self.make_worksheet()
		doc.insert()
		for row in doc.readings:
			row.value = {"m1": 2307.5, "m2": 689.5}.get(row.input_code)
			row.has_value = 0
		doc.save()
		doc.reload()

		self.assertTrue(all(r.has_value for r in doc.readings))
		doc.submit()
		self.assertTrue(doc.certificate_no)

	# --------------------------------------------------------- calibration
	#
	# check_calibration() falls back from the worksheet row to a Custom Field
	# on Asset (custom_calibration_due) when the technician leaves the row's
	# own date blank. That field is created by ensure_asset_calibration_field
	# in setup/roles.py on install and migrate -- it does not exist until
	# then, and a site that has not run it must still be able to save a
	# worksheet naming an apparatus, not throw a bare "field not permitted"
	# error from the database layer.

	def test_naming_an_apparatus_with_no_calibration_date_anywhere_is_recorded_not_recorded(self):
		"""No date on the row, and no date on the Asset: save must not throw."""
		asset = self._make_asset("Test Compression Machine")

		doc = self.make_worksheet()
		doc.append("equipment", {"asset": asset.name})
		doc.insert()  # must not raise

		row = doc.equipment[0]
		self.assertEqual(row.calibration_status, "Not recorded")

	def test_an_asset_level_calibration_date_is_honoured_when_the_row_has_none(self):
		"""The Asset-level date is read, not just tolerated -- an expired one
		blocks the save exactly as an expired row-level date would."""
		asset = self._make_asset("Test Balance")
		frappe.db.set_value("Asset", asset.name, "custom_calibration_due", add_days(nowdate(), -1))

		doc = self.make_worksheet()
		doc.append("equipment", {"asset": asset.name})
		with self.assertRaises(frappe.ValidationError) as ctx:
			doc.insert()
		self.assertIn("lapsed", str(ctx.exception))

	def _make_asset(self, asset_name):
		"""An Asset just complete enough to save. What check_calibration reads
		is the custom_calibration_due field and the row it sits on, not
		ERPNext's depreciation bookkeeping, so this borrows whatever
		fixed-asset Item and Asset Category the site already has (ERPNext's
		own demo data, or another app's) rather than building a chart of
		accounts from nothing.
		"""
		item = frappe.db.get_value("Item", {"is_fixed_asset": 1}, ["name", "asset_category"], as_dict=True)
		if not item:
			category = frappe.get_all("Asset Category", limit=1)
			if not category:
				frappe.get_doc({
					"doctype": "Asset Category", "asset_category_name": "Test Lab Apparatus",
				}).insert(ignore_permissions=True, ignore_mandatory=True)
				category = [frappe._dict(name="Test Lab Apparatus")]
			code = "Test Lab Apparatus Item"
			frappe.get_doc({
				"doctype": "Item", "item_code": code, "item_name": code,
				"item_group": frappe.db.get_value("Item Group", {"is_group": 0}, "name"),
				"is_fixed_asset": 1, "is_stock_item": 0, "asset_category": category[0].name,
			}).insert(ignore_permissions=True, ignore_mandatory=True)
			item = frappe._dict(name=code, asset_category=category[0].name)

		company = ensure_company()
		return frappe.get_doc({
			"doctype": "Asset", "asset_type": "Existing Asset", "asset_name": asset_name,
			"item_code": item.name, "asset_category": item.asset_category,
			"company": company, "available_for_use_date": nowdate(),
			"purchase_date": nowdate(), "gross_purchase_amount": 1000, "net_purchase_amount": 1000,
		}).insert(ignore_permissions=True, ignore_mandatory=True)

	# ------------------------------------------------------- the certificate
	#
	# certificate_layout() is what the Test Certificate print format renders.
	# Kept in the controller rather than in the format's Jinja so the transpose
	# (determinations down, specimens across) can be asserted here.

	def test_the_certificate_shows_readings_down_and_specimens_across(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()

		layout = doc.certificate_layout()
		self.assertEqual(layout["specimens"], [1, 2])

		m1 = next(r for r in layout["determinations"] if r["code"] == "m1")
		self.assertEqual(m1["label"], "Mass of original test specimen")
		self.assertEqual(m1["cells"][1], 2307.5)
		self.assertEqual(m1["cells"][2], 2322.4)

		acv = next(r for r in layout["results"] if r["code"] == "acv")
		self.assertEqual(acv["cells"][1], 29.88)
		self.assertEqual(acv["cells"][2], 29.02)

		# the whole-test average carries no specimen, so it sits under index 0
		avg = next(r for r in layout["results"] if r["code"] == "acv_avg")
		self.assertTrue(avg["per_test"])
		self.assertEqual(avg["cells"][0], 29.45)

	def test_the_certificate_leaves_out_intermediate_results(self):
		"""Only what the method marks is_reported reaches the client."""
		method = frappe.get_doc("Test Method", self.method)
		unreported = [f.output_code for f in method.formulas if not f.is_reported]

		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()

		shown = {r["code"] for r in doc.certificate_layout()["results"]}
		for code in unreported:
			self.assertNotIn(code, shown)

	def test_the_certificate_renders_for_a_real_authorised_worksheet(self):
		doc = self.make_worksheet()
		doc.insert()
		self.fill(doc, {1: {"m1": 2307.5, "m2": 689.5}, 2: {"m1": 2322.4, "m2": 673.9}})
		doc.save()
		doc.submit()
		doc.reload()

		html = frappe.get_print("Test Worksheet", doc.name, print_format="Test Certificate")
		self.assertIn(doc.certificate_no, html)
		self.assertIn("Materials Technologist", html)
		self.assertIn("29.45", html)


class TestReadingTemplates(TestWorksheetFlow):
	"""The uploader the client asked for, and the ways a file can be wrong.

	The uploader is one piece of code; the TEMPLATE is per method and derived
	from it, so a method added tomorrow has a correct template the moment it is
	saved and a method that gains an input cannot keep a stale one.
	"""

	def template_for(self, doc):
		from lab_management.lab_management.doctype.test_worksheet.test_worksheet import (
			reading_template,
		)

		return reading_template(doc.name)["csv"]

	def upload(self, doc, csv_text):
		from lab_management.lab_management.doctype.test_worksheet.test_worksheet import (
			upload_readings,
		)

		return upload_readings(doc.name, csv_text)

	def filled(self, csv_text, m1="3400,3400", m2="800,812"):
		lines = []
		for line in csv_text.splitlines():
			if line.startswith("Mass of original"):
				lines.append(f"Mass of original test specimen,m1,{m1}")
			elif line.startswith("Mass passing"):
				lines.append(f"Mass passing 2.36 mm sieve,m2,{m2}")
			else:
				lines.append(line)
		return "\n".join(lines)

	def test_the_template_is_built_from_the_method(self):
		doc = self.make_worksheet().insert()
		csv_text = self.template_for(doc)

		# a column per specimen, a row per determination, codes carried along
		self.assertIn("specimen_1", csv_text)
		self.assertIn("specimen_2", csv_text)
		for code in ("m1", "m2"):
			self.assertIn(code, csv_text)
		# and the technician reads labels, not codes
		self.assertIn("Mass of original test specimen", csv_text)

	def test_a_filled_template_places_readings_and_calculates(self):
		doc = self.make_worksheet().insert()
		result = self.upload(doc, self.filled(self.template_for(doc)))
		self.assertEqual(result["placed"], 4)

		doc.reload()
		self.assertEqual(
			{(r.input_code, r.specimen_index): r.value for r in doc.readings},
			{("m1", 1): 3400.0, ("m1", 2): 3400.0, ("m2", 1): 800.0, ("m2", 2): 812.0},
		)
		# the formula ran, exactly as it does when the values are typed
		average = [o for o in doc.outputs if o.output_code == "acv_avg"][0]
		self.assertAlmostEqual(average.value, 23.71, places=1)

	def test_a_bad_file_changes_nothing_and_says_why(self):
		"""Refusals are the point.

		Frappe's own Data Import drops a row whose code the method does not
		declare and says nothing, which is how a worksheet ends up computing an
		average from one specimen of two and looking finished. Every refusal
		here has to name the row it is refusing.
		"""
		doc = self.make_worksheet().insert()
		self.upload(doc, self.filled(self.template_for(doc)))
		doc.reload()
		before = {(r.input_code, r.specimen_index): r.value for r in doc.readings}

		template = self.template_for(doc)
		cases = {
			"banana": self.filled(template, m2="800,banana"),
			"mass_2": template.replace(
				"Mass passing 2.36 mm sieve,m2,,", "Mass passing 2.36 mm sieve,mass_2,,900,910"
			),
			"Do not edit this row": "name,value\nfoo,1\n",
		}
		for expected_in_message, text in cases.items():
			with self.assertRaises(frappe.ValidationError) as caught:
				self.upload(doc, text)
			self.assertIn(expected_in_message, frappe.utils.strip_html(str(caught.exception)))

		doc.reload()
		self.assertEqual(
			before,
			{(r.input_code, r.specimen_index): r.value for r in doc.readings},
			"a refused file must leave the worksheet exactly as it was",
		)

	def test_a_submitted_worksheet_refuses_an_upload(self):
		doc = self.make_worksheet().insert()
		self.upload(doc, self.filled(self.template_for(doc)))
		doc.reload()
		template = self.template_for(doc)
		doc.submit()

		with self.assertRaises(frappe.ValidationError):
			self.upload(doc, self.filled(template, m1="3500,3500"))
