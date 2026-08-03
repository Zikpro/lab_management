app_name = "lab_management"
app_title = "Lab Management"
app_publisher = "ZIKPRO LTD"
app_description = (
	"Materials testing laboratory management: sample registration, test worksheets "
	"against published standards, technical review, and numbered test certificates. "
	"Country-blind by design."
)
app_email = "info@zikpro.com"
app_license = "gpl-3.0"

# The lab bills work to customers and charges internal tests to projects, so it
# needs the Selling, Stock, Asset and Accounts doctypes ERPNext provides.
required_apps = ["frappe", "erpnext"]

# Each item in the list will be shown as an app in the apps page
add_to_apps_screen = [
	{
		"name": "lab_management",
		"title": "Lab Management",
		# Must match the desk route convention of the installed Frappe version --
		# a route that does not resolve leaves the desk redirecting to /undefined.
		"route": "/app/lab-management",
		# Frappe's icon-generation loop reads app_details[0]["logo"] for every
		# installed app in a single pass and aborts on the first exception, so
		# a missing key here blocks app-tile creation for every app installed
		# afterwards -- the "Error creating icons 'logo'" seen on install.
		"logo": "/assets/lab_management/images/lab-management-logo.svg",
	}
]

# Installation
# ------------

after_install = "lab_management.setup.roles.after_install"
after_migrate = "lab_management.setup.roles.after_migrate"

# Desk assets
# -----------

app_include_js = "/assets/lab_management/js/entry_panel.js"

# Only loaded on the Asset form, which is where lab instruments are registered.
doctype_js = {"Asset": "public/js/asset_calibration.js"}
app_include_css = "/assets/lab_management/css/entry_panel.css"

# Scheduled tasks
# ---------------

scheduler_events = {
	"daily": [
		"lab_management.tasks.check_calibration_expiry",
	],
}

# Document events
# ---------------

doc_events = {
	"Sales Invoice": {
		# Cancelling an invoice must release its tests to be billed again,
		# otherwise a mistaken invoice strands that work permanently.
		"on_cancel": "lab_management.billing.on_sales_invoice_cancel",
	},
}
