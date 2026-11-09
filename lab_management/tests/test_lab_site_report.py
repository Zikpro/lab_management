# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Lab Site Report: the laboratory's copy of Geotech's "Daily Survey / Lab / Site Report".

The oracle is the client's own report -- client (or internal work), who attended,
the apparatus used, the samples taken, three yes/no questions, work done, photos --
and the surveyors' version of it agreed on 7 Nov 2026 (CM-DSR-LAB-DUPLICATE-1).
"""

import base64
import io
import json
import os
import re
from unittest.mock import patch

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import add_days, nowdate
from frappe.utils.pdf import get_pdf
from PIL import Image
from pypdf import PdfReader

from lab_management.tests.test_worksheet_flow import ensure_company, ensure_customer


class TestLabSiteReport(FrappeTestCase):
	def setUp(self):
		self.company = ensure_company()
		self.customer = ensure_customer()
		self.job = frappe.get_doc({
			"doctype": "Laboratory Job", "customer": self.customer, "date_received": nowdate(),
			"site_location": "Ceel Macaan quarry", "coordinates": "2.045979, 45.357145",
		}).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def report(self, **kwargs):
		values = {"doctype": "Lab Site Report", "report_date": nowdate(), "shift": "Day"}
		values.update(kwargs)
		return frappe.get_doc(values)

	def a_sample(self, job):
		return frappe.get_doc({
			"doctype": "Laboratory Sample", "job": job, "material_stream": "Soil",
			"sample_description": "Trial pit TP-1, 1.5 m", "date_sampled": nowdate(),
		}).insert(ignore_permissions=True).name

	def test_the_job_fills_the_client_and_the_place(self):
		doc = self.report(job=self.job.name).insert(ignore_permissions=True)
		self.assertEqual((doc.customer, doc.location, doc.coordinates),
						 (self.customer, "Ceel Macaan quarry", "2.045979, 45.357145"))

	def test_a_report_with_no_client_is_refused(self):
		with self.assertRaisesRegex(frappe.ValidationError, "Set Client"):
			self.report().insert(ignore_permissions=True)

	def test_internal_work_needs_no_client(self):
		from lab_management.tests.test_lab_record import a_project

		# Internal work is charged to a project; it has no client.
		internal = frappe.get_doc({"doctype": "Laboratory Job", "is_internal": 1, "project": a_project(),
								   "date_received": nowdate()}).insert(ignore_permissions=True)
		doc = self.report(job=internal.name).insert(ignore_permissions=True)
		self.assertEqual((doc.is_internal, doc.customer), (1, None))

	def test_a_report_without_a_job_names_its_client_and_saves(self):
		doc = self.report(customer=self.customer, location="Shaqo survey site").insert(ignore_permissions=True)
		self.assertEqual(doc.location, "Shaqo survey site")

	def test_the_company_is_never_blank(self):
		"""The letterhead prints doc.company; blank prints "None" in the laboratory's place."""
		doc = self.report(job=self.job.name).insert(ignore_permissions=True)
		self.assertTrue(doc.company)

	def test_a_sample_from_another_job_is_refused(self):
		other = frappe.get_doc({"doctype": "Laboratory Job", "customer": self.customer,
								"date_received": nowdate()}).insert(ignore_permissions=True)
		with self.assertRaisesRegex(frappe.ValidationError, "belongs to job"):
			self.report(job=self.job.name, samples=[{"sample": self.a_sample(other.name)}]).insert(
				ignore_permissions=True)

	def test_a_sample_of_this_job_is_kept(self):
		sample = self.a_sample(self.job.name)
		doc = self.report(job=self.job.name, samples=[{"sample": sample}]).insert(ignore_permissions=True)
		self.assertEqual([r.sample for r in doc.samples], [sample])

	def test_an_accident_must_be_described(self):
		with self.assertRaisesRegex(frappe.ValidationError, "say what happened"):
			self.report(job=self.job.name, accident_occurred=1, accident_details=" ").insert(ignore_permissions=True)

	def test_a_future_date_is_refused(self):
		with self.assertRaisesRegex(frappe.ValidationError, "in the future"):
			self.report(job=self.job.name, report_date=add_days(nowdate(), 1)).insert(ignore_permissions=True)

	def test_one_report_per_job_date_and_shift(self):
		self.report(job=self.job.name).insert(ignore_permissions=True)
		with self.assertRaisesRegex(frappe.ValidationError, "already exists"):
			self.report(job=self.job.name).insert(ignore_permissions=True)
		self.report(job=self.job.name, shift="Night").insert(ignore_permissions=True)

	def test_blank_rows_the_form_opened_with_are_dropped(self):
		doc = self.report(job=self.job.name, engineers=[{"person_name": "Eng Fartun Abdinasir Ali"}, {"person_name": ""}],
						  labour=[{"headcount": 0}]).insert(ignore_permissions=True)
		self.assertEqual((len(doc.engineers), len(doc.labour)), (1, 0))

	def test_calibration_is_shown_not_enforced(self):
		"""A lapsed instrument is recorded as Expired, not refused: hiding it from the
		report would hide the one fact a reviewer needs."""
		doc = self.report(job=self.job.name, equipment=[
			{"asset": "-", "calibration_due": add_days(nowdate(), -1)},
			{"asset": "-", "calibration_due": add_days(nowdate(), 30)},
		])
		doc.set_calibration_status()
		self.assertEqual([r.calibration_status for r in doc.equipment], ["Expired", "Valid"])

	def test_the_report_prints_what_the_client_reads(self):
		sample = self.a_sample(self.job.name)
		doc = self.report(job=self.job.name, samples=[{"sample": sample}],
						  engineers=[{"person_name": "Eng Abdimalik Mohamed Salad", "role": "Lab Technician"}],
						  labour=[{"headcount": 2, "hours_worked": 5, "remarks": "trial pit excavation"}],
						  work_completed="<p>Sampled trial pit TP-1.</p>", visitors_on_site=1,
						  visitor_details="The resident engineer").insert(ignore_permissions=True)
		html = frappe.get_print("Lab Site Report", doc.name, print_format="Lab Site Report")
		client = frappe.db.get_value("Customer", self.customer, "customer_name") or self.customer
		for expected in ("Lab Site Report", client, "Ceel Macaan quarry", "Engineers / Technicians on Site",
						 "Eng Abdimalik Mohamed Salad", "Samples Taken", sample, "Trial pit TP-1", "Daily Survey",
						 "Any visitors on site?", "The resident engineer", "Labour on Site", "trial pit excavation",
						 "Sampled trial pit TP-1."):
			self.assertIn(expected, html, f"the printed report does not carry {expected!r}")
		self.assertNotIn(">None<", html)

	def test_it_is_on_the_lab_workspace(self):
		path = frappe.get_app_path("lab_management", "lab_management", "workspace", "lab_management", "lab_management.json")
		links = [row.get("link_to") for row in json.load(open(path))["links"]]
		self.assertIn("Lab Site Report", links)
		self.assertLess(links.index("Laboratory Job"), links.index("Lab Site Report"),
						"the job a report belongs to comes before the report in the menu")

	def test_field_staff_can_raise_one_and_only_coordinators_approve(self):
		perms = {p["role"]: p for p in json.load(open(os.path.join(
			frappe.get_app_path("lab_management", "lab_management", "doctype", "lab_site_report"),
			"lab_site_report.json")))["permissions"]}
		self.assertTrue(perms["Lab Technician"].get("create") and not perms["Lab Technician"].get("submit"))
		self.assertTrue(perms["Lab Coordinator"].get("submit"))
		self.assertFalse(perms["Technical Reviewer"].get("write"))


# As the editor stores it: its wrapper, and an empty paragraph holding one invisible mark between lines.
WORK = ('<div class="ql-editor read-mode"><p>Work Completed:</p><p>\u200e</p><p>\u200e- Took four undisturbed samples from '
		"trial pit TP-1 and logged the strata against the approved investigation plan.</p><p>\u200e</p><p>\u200e- One sample "
		"was disturbed in handling and will be taken again before the next stage of testing.</p><p>\u200e</p><p>\u200eRemarks:</p>"
		"<p>\u200eThe remaining samples were sealed and labelled and should reach the laboratory before any further work "
		"proceeds.</p><p>\u200e</p></div>")


class TestLabSiteReportPrint(FrappeTestCase):
	"""The same layout faults Abdullahi found on the Surveyor Report (SVR-2026-00001, 9 Nov 2026): a few lines and
	three photos ran to four pages with the right edge of the text cut off. Measured on the PDF, which is what he holds."""

	def tearDown(self):
		frappe.db.rollback()

	def report(self):
		ensure_company()
		buffer = io.BytesIO()
		Image.new("RGB", (900, 900), (120, 150, 90)).save(buffer, "JPEG")
		picture = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
		return frappe.get_doc({
			"doctype": "Lab Site Report", "report_date": nowdate(), "shift": "Day", "customer": ensure_customer(),
			"location": "Ceel Macaan quarry", "work_completed": WORK,
			"photos": [{"image": picture, "caption": "", "include_in_print": 1} for _ in range(3)],
		}).insert(ignore_permissions=True)

	def html(self, doc):
		return frappe.get_print(doc.doctype, doc.name, print_format="Lab Site Report")

	def pdf(self, doc):
		# A test site has no web server for the stylesheet link; the format's own styles are inline.
		html = re.sub(r"<link[^>]*>|<script[^>]*></script>", "", self.html(doc))
		with patch("frappe.utils.pdf.scrub_urls", lambda page: page):  # no absolute links to a host that is not served
			return PdfReader(io.BytesIO(get_pdf(html, {"load-error-handling": "ignore", "load-media-error-handling": "ignore",
													 # the page a company letterhead leaves
													 "margin-top": "52mm", "margin-bottom": "44mm"})))

	def test_a_few_lines_and_three_photos_fit_on_one_page(self):
		self.assertEqual(len(self.pdf(self.report()).pages), 1)

	def test_the_work_is_printed_whole(self):
		text = " ".join(self.pdf(self.report()).pages[0].extract_text().split())
		self.assertIn("taken again before the next stage of testing", text)
		self.assertIn("reach the laboratory before any further work proceeds", text)

	def test_the_editors_wrapper_and_blank_paragraphs_are_not_printed(self):
		html = self.html(self.report())
		self.assertNotIn('class="ql-editor', html)
		self.assertNotIn("<p>\u200e</p>", html)
