# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Scheduled work.

An expired calibration already blocks a worksheet at the point of use, which
protects the certificate but tells the laboratory too late -- the technician
finds out with the sample already prepared. This warns beforehand.
"""

import frappe
from frappe import _
from frappe.utils import add_days, getdate, now_datetime, nowdate

#: Days of notice, when Laboratory Settings does not say.
DEFAULT_ALERT_DAYS = 14


def check_calibration_expiry():
	"""Warn the laboratory about apparatus whose calibration is running out.

	Runs daily. Only considers assets the laboratory has actually used on a
	worksheet -- the company's whole fixed asset register is not the
	laboratory's problem, and alerting on all of it would train people to
	ignore the alert.

	Wrapped so a failure is visible. A scheduled job that raises into the
	worker log and nowhere else is indistinguishable from one finding nothing
	to report, and this is the job that stands between an expired instrument
	and a certificate issued under it. The run is stamped either way, so
	"no alerts today" can be told apart from "this has not run since Tuesday".
	"""
	try:
		found = _check_calibration_expiry()
	except Exception:
		frappe.log_error(
			title="Lab Management: calibration check failed",
			message=frappe.get_traceback(),
		)
		_stamp_run("Failed")
		raise

	_stamp_run("Ran")
	return found


def _stamp_run(outcome):
	"""A heartbeat, so silence can be told from success.

	Deliberately unguarded. Swallowing a failed stamp would leave the previous
	run's timestamp in place, which reads as healthy -- the exact failure this
	field exists to expose.
	"""
	frappe.db.set_single_value(
		"Laboratory Settings",
		"last_calibration_check",
		f"{now_datetime()} — {outcome}",
	)


def _check_calibration_expiry():
	if not frappe.db.has_column("Asset", "custom_calibration_due"):
		return

	settings = frappe.get_single("Laboratory Settings")
	days = int(settings.calibration_alert_days or DEFAULT_ALERT_DAYS)
	horizon = add_days(nowdate(), days)

	lab_assets = frappe.db.sql_list(
		"""select distinct asset from `tabTest Equipment` where asset is not null"""
	)
	if not lab_assets:
		return

	due = frappe.get_all(
		"Asset",
		filters={
			"name": ["in", lab_assets],
			"custom_calibration_due": ["<=", horizon],
			"docstatus": ["<", 2],
		},
		fields=["name", "asset_name", "custom_calibration_due"],
		order_by="custom_calibration_due",
	)
	if not due:
		return

	recipients = lab_recipients()
	if not recipients:
		return

	today = getdate(nowdate())
	for asset in due:
		expired = getdate(asset.custom_calibration_due) < today
		subject = _("Calibration {0}: {1}").format(
			_("expired") if expired else _("due soon"), asset.asset_name or asset.name
		)
		message = _("Calibration for {0} {1} on {2}.").format(
			frappe.bold(asset.asset_name or asset.name),
			_("expired") if expired else _("is due"),
			frappe.format(asset.custom_calibration_due, "Date"),
		)
		if expired:
			message += " " + _("Worksheets naming it cannot be authorised until it is recalibrated.")

		notify(recipients, subject, message, asset.name)

	return len(due)


def lab_recipients():
	"""Whoever is responsible for calibration: the laboratory's managers."""
	return frappe.get_all(
		"Has Role",
		filters={"role": "Lab Manager", "parenttype": "User"},
		pluck="parent",
	)


def notify(recipients, subject, message, asset):
	"""One notification per asset per day, not one per run."""
	for user in recipients:
		already = frappe.db.exists(
			"Notification Log",
			{
				"for_user": user,
				"document_type": "Asset",
				"document_name": asset,
				"subject": subject,
				"creation": [">=", nowdate()],
			},
		)
		if already:
			continue

		frappe.get_doc({
			"doctype": "Notification Log",
			"for_user": user,
			"type": "Alert",
			"document_type": "Asset",
			"document_name": asset,
			"subject": subject,
			"email_content": message,
		}).insert(ignore_permissions=True)
