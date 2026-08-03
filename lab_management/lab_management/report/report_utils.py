# Copyright (c) 2026, ZIKPRO LTD and contributors
# For license information, please see license.txt

"""Shared filter handling for the laboratory's reports.

Every report offers the same Project and date range, and each one was building
the identical conditions-and-values block with only the column names changing.
Six copies is six chances to miss one when a filter is added that every report
should honour -- and a report that ignores a filter it displays is worse than
one that does not offer it, because the reader believes the list is scoped.
It also supplies ``today``, which every report needs and none should take from
the database. MariaDB's ``curdate()`` is the date where the database server
thinks it is, not where the laboratory is. On a hosted site those are routinely
different: this app's own bench answers 2026-08-03 while its database answers
2026-08-04 for four hours every night, and Mogadishu sits three hours ahead of
UTC, so a laboratory working an evening shift would have had every "days
overdue" and "days until calibration lapses" reading a day out. Binding the
site's own date makes the arithmetic agree with the calendar on the wall.
"""

from frappe.utils import nowdate


def where_clause(filters, columns, date_column=None):
	"""Build a SQL fragment and its parameters from the standard filters.

	``columns``      {filter name: sql column} for straight equality filters
	``date_column``  the column ``from_date``/``to_date`` range over, if any

	Returns ``(fragment, values)`` where the fragment is already prefixed with
	``and`` and is safe to interpolate: only column names this caller supplied
	reach the SQL, and every filter value is bound as a parameter.
	"""
	# Available to every report as %(today)s. See the module docstring for why
	# this must not be curdate().
	conditions, values = [], {"today": nowdate()}

	for name, column in (columns or {}).items():
		value = (filters or {}).get(name)
		if value:
			conditions.append(f"{column} = %({name})s")
			values[name] = value

	if date_column:
		if (filters or {}).get("from_date"):
			conditions.append(f"{date_column} >= %(from_date)s")
			values["from_date"] = filters["from_date"]
		if (filters or {}).get("to_date"):
			conditions.append(f"{date_column} <= %(to_date)s")
			values["to_date"] = filters["to_date"]

	fragment = (" and " + " and ".join(conditions)) if conditions else ""
	return fragment, values
