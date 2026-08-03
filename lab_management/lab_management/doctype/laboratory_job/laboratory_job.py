# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class LaboratoryJob(Document):
	def validate(self):
		self.apply_default_specification()
		self.validate_customer_or_project()

	def apply_default_specification(self):
		"""Start a job on the laboratory's usual specification.

		Without one, every result is measured against nothing and every
		certificate reports a bare number -- which is how both seeded
		certificates came out with no verdict at all. The default lives in
		Laboratory Settings so the laboratory can change it without a release,
		and it only fills a blank: a job that names its own specification is
		never overridden.
		"""
		if self.specification:
			return
		self.specification = frappe.db.get_single_value(
			"Laboratory Settings", "default_specification"
		)

	def validate_customer_or_project(self):
		"""mandatory_depends_on on customer/project only ever runs in the
		browser -- Frappe does not evaluate it server side, so a script or an
		API call could otherwise save internal work with nothing to charge
		it to, or external work with no client to bill. This is the one place
		that actually enforces what the form merely asks for.
		"""
		if self.is_internal and not self.project:
			frappe.throw(
				_("Internal work needs a Project to charge its tests to."),
				title=_("Project required"),
			)
		if not self.is_internal and not self.customer:
			frappe.throw(
				_("A Laboratory Job needs a Client, unless it is marked Internal Work."),
				title=_("Client required"),
			)
