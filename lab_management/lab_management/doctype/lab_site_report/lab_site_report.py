# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""The lab team's daily site report (Geotech, 7 Nov 2026; CM-DSR-LAB-DUPLICATE-1).

Geotech's own template is a "Daily Survey / Lab / Site Report": the surveyors file it
in Construction Management, and this is the laboratory's copy of the same report,
built on the lab's own records -- the Laboratory Job it belongs to, the Laboratory
Samples taken, and the lab's apparatus with its calibration status.

Every rule below runs on the server: `mandatory_depends_on` and fetches are applied by
the form only, and an import or an API call never passes through the form.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint, getdate, nowdate

JOB_FILLS = (("customer", "customer"), ("project", "project"), ("location", "site_location"), ("coordinates", "coordinates"))


class LabSiteReport(Document):
	def before_insert(self):
		if not self.prepared_by:
			self.prepared_by = frappe.db.get_value(
				"Employee", {"user_id": frappe.session.user, "status": "Active"}, "name")

	def validate(self):
		self.fill_from_the_job()
		self.a_client_is_named_unless_internal()
		self.set_company()
		self.drop_untouched_rows()
		self.date_is_not_in_the_future()
		self.samples_belong_to_the_job()
		self.an_accident_is_described()
		self.set_calibration_status()
		self.one_report_per_day_and_shift()

	def fill_from_the_job(self):
		if not self.job:
			self.is_internal = 0
			return
		job = frappe.db.get_value(
			"Laboratory Job", self.job, ["is_internal", *(src for _dst, src in JOB_FILLS)], as_dict=True)
		if not job:
			return
		self.is_internal = cint(job.is_internal)
		for dst, src in JOB_FILLS:
			if not self.get(dst) and job.get(src):
				self.set(dst, job.get(src))

	def a_client_is_named_unless_internal(self):
		if self.is_internal or self.customer:
			return
		frappe.throw(
			_("Set Client -- who this report is for. Choosing a Laboratory Job fills it; internal work needs none."),
			title=_("Client required"))

	def set_company(self):
		"""The letterhead prints doc.company, and a blank one prints "None" where the
		laboratory's name belongs -- the defect CM's site reports shipped with once."""
		self.company = (
			(self.prepared_by and frappe.db.get_value("Employee", self.prepared_by, "company"))
			or (self.project and frappe.db.get_value("Project", self.project, "company"))
			or frappe.defaults.get_global_default("company"))

	def drop_untouched_rows(self):
		"""The grid opens with one empty row; a row nobody typed in is not a record."""
		for table, meaningful in (("engineers", ("person_name", "role", "employee")),
								  ("labour", ("trade", "headcount", "hours_worked", "remarks")),
								  ("photos", ("image", "caption"))):
			rows = self.get(table) or []
			kept = [r for r in rows if any(r.get(f) not in (None, "", 0) for f in meaningful)]
			if len(kept) != len(rows):
				self.set(table, kept)
				for idx, row in enumerate(self.get(table), start=1):
					row.idx = idx

	def date_is_not_in_the_future(self):
		if self.report_date and getdate(self.report_date) > getdate(nowdate()):
			frappe.throw(_("Date {0} is in the future.").format(frappe.format(self.report_date, "Date")))

	def samples_belong_to_the_job(self):
		if not self.job:
			return
		for row in self.samples or []:
			job = frappe.db.get_value("Laboratory Sample", row.sample, "job")
			if job and job != self.job:
				frappe.throw(_("Sample {0} belongs to job {1}, not {2}.").format(row.sample, job, self.job))

	def an_accident_is_described(self):
		if self.accident_occurred and not (self.accident_details or "").strip():
			frappe.throw(_("Accident is ticked, so say what happened in Accident Details."),
						 title=_("Accident not described"))

	def set_calibration_status(self):
		"""Shown, not enforced. A site report records what was used; refusing to record a
		lapsed instrument would hide the very fact a reviewer needs. The Test Worksheet is
		where an out-of-calibration result is stopped."""
		has_field = frappe.get_meta("Asset").has_field("custom_calibration_due")
		today = getdate(nowdate())
		for row in self.equipment or []:
			due = row.calibration_due or (has_field and frappe.db.get_value("Asset", row.asset, "custom_calibration_due"))
			if not due:
				row.calibration_status = "Not recorded"
			else:
				row.calibration_status = "Expired" if getdate(due) < today else "Valid"

	def one_report_per_day_and_shift(self):
		"""One per job (or client) per date and shift. A unique field would make Amend
		impossible, because the amended draft copies the value verbatim."""
		key = ("job", self.job) if self.job else ("customer", self.customer) if self.customer else None
		if not key:
			return
		existing = frappe.db.exists("Lab Site Report", {
			key[0]: key[1], "report_date": self.report_date, "shift": self.shift,
			"docstatus": ("<", 2), "name": ("!=", self.name)})
		if existing:
			frappe.throw(_("{0} already exists for {1} on {2} ({3} shift).").format(
				existing, key[1], frappe.format(self.report_date, "Date"), self.shift))
