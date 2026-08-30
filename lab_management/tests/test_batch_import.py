# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Booking in a whole run of tests from one file."""

import frappe

from lab_management.batch_import import batch_template, upload_worksheets
from lab_management.tests.test_worksheet_flow import TestWorksheetFlow


class TestBatchImport(TestWorksheetFlow):
	def template(self):
		return batch_template(self.method)["csv"].rstrip("\n")

	def row(self, sample, m1="3000,3000", m3="2295,2280"):
		"""One worksheet: the fixed columns, then the readings in column order."""
		return f"{sample},{frappe.utils.today()},{self.technician},,{m1},{m3}"

	def second_sample(self):
		return frappe.get_doc({
			"doctype": "Laboratory Sample", "job": self.job.name,
			"material_stream": "Aggregate", "sample_description": "Crushed stone 2",
			"date_sampled": frappe.utils.today(),
		}).insert(ignore_permissions=True).name

	def test_the_template_names_its_method_and_one_column_per_specimen(self):
		csv_text = self.template()
		self.assertIn(self.method, csv_text)          # so a file cannot be crossed over
		for column in ("sample", "date_tested", "technician", "apparatus"):
			self.assertIn(column, csv_text)
		# derived from the METHOD, not hardcoded: the fixture's codes are not the
		# demo site's, and a test that assumes either is testing the wrong thing
		method = frappe.get_doc("Test Method", self.method)
		count = max(1, int(method.specimen_count or 1))
		for row in method.inputs:
			if row.scope == "Per Specimen":
				for i in range(1, count + 1):
					self.assertIn(f"{row.input_code}_s{i}", csv_text)
			else:
				self.assertIn(row.input_code, csv_text)

	def test_one_row_becomes_one_worksheet_and_calculates(self):
		other = self.second_sample()
		text = "\n".join([self.template(),
		                  self.row(self.sample.name),
		                  self.row(other, m3="2301,2288")]) + "\n"
		result = upload_worksheets(self.method, text)
		self.assertEqual(result["count"], 2)

		for name in result["created"]:
			doc = frappe.get_doc("Test Worksheet", name)
			# 🔴 Never submitted. Submitting is authorising, and authorising needs
			# a second pair of eyes -- a bulk import that submitted would drive
			# straight through the separation of duties the certificate rests on.
			self.assertEqual(doc.docstatus, 0)
			self.assertTrue([o for o in doc.outputs if o.output_code == "acv_avg"],
			                "the results should already be calculated")

	def test_a_bad_file_creates_nothing_at_all(self):
		"""Half an import is worse than none: nobody can tell which half arrived."""
		before = frappe.db.count("Test Worksheet")
		cases = (
			("banana", "\n".join([self.template(),
			                      self.row(self.sample.name, m1="3000,banana")])),
			("does not exist", "\n".join([self.template(),
			                              self.row("GEO-NOT-A-SAMPLE")])),
			("Do not edit this row", "sample,value\nGEO-1,3\n"),
		)
		for expected, text in cases:
			with self.assertRaises(frappe.ValidationError) as caught:
				upload_worksheets(self.method, text + "\n")
			self.assertIn(expected, frappe.utils.strip_html(str(caught.exception)))
		self.assertEqual(before, frappe.db.count("Test Worksheet"))

	def test_a_file_made_for_another_method_is_refused(self):
		"""The reading columns belong to the method and do not carry across."""
		text = self.template().replace(f"Do not edit this row,{self.method}",
		                               "Do not edit this row,TM-SOMETHING-ELSE")
		text = "\n".join([text, self.row(self.sample.name)]) + "\n"
		with self.assertRaises(frappe.ValidationError) as caught:
			upload_worksheets(self.method, text)
		self.assertIn("TM-SOMETHING-ELSE", frappe.utils.strip_html(str(caught.exception)))
