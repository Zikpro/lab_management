#!/usr/bin/env python3
"""Flag numeric fields that represent a bounded real-world quantity and have
no validation rejecting out-of-domain values.

Mechanical, not judgment-based: it reports candidates, a human decides. A
depth of -5 m, a specimen count of 0 or a rounding precision of 40 are not
opinions about the data, they are impossible, and a laboratory that accepts
them will certify from them.

    python scripts/scan_field_validation.py [--quiet]

Exits non-zero when an unvalidated candidate remains, so it can gate a build.
"""

import json
import os
import re
import sys

NUMERIC = {"Float", "Int", "Percent", "Currency"}

#: Names that denote a quantity with a floor, a ceiling, or both.
BOUNDED = (
    "depth", "diameter", "count", "precision", "days", "length", "area",
    "volume", "mass", "weight", "height", "rate", "amount", "percent",
    "temperature", "value", "reading", "load", "index",
)

#: Fields whose domain is genuinely unbounded, or bounded only by the method
#: the laboratory configures rather than by physics.
SKIP = {
    ("Test Reading", "value"),          # a measurement; the method sets its range
    ("Test Output", "value"),           # computed from readings
    ("Test Method Input", "min_value"), # the method author IS the bound
    ("Test Method Input", "max_value"),
    ("Test Method Acceptance", "min_value"),
    ("Test Method Acceptance", "max_value"),
    ("Specification Limit", "min_value"),
    ("Specification Limit", "max_value"),
    ("Test Output", "specimen_index"),
    ("Test Reading", "specimen_index"),
}


def validating_functions(source):
    """Source of every function in a controller that raises.

    Validation legitimately lives away from the field: a child-table field is
    usually checked on its parent, and a loop over several fields throws once
    for all of them. So the unit of search is the whole function that throws,
    not the two lines around the field name.
    """
    blocks, current = [], []
    for line in source.split("\n"):
        if re.match(r"\s*def ", line) and current:
            blocks.append("\n".join(current))
            current = []
        current.append(line)
    blocks.append("\n".join(current))
    return [b for b in blocks if "frappe.throw" in b]


def controllers(root):
    """Every controller's source, keyed by the DocType it governs."""
    out = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            if not name.endswith(".json"):
                continue
            path = os.path.join(dirpath, name)
            try:
                spec = json.load(open(path))
            except ValueError:
                continue
            if spec.get("doctype") != "DocType":
                continue
            py = path[:-5] + ".py"
            out[spec.get("name")] = (spec, open(py).read() if os.path.exists(py) else "")
    return out


def scan(app_root):
    doctypes = controllers(os.path.join(app_root, "lab_management", "lab_management", "doctype"))

    # One pool of every validating function in the app, because a child
    # table's fields are checked on the parent that owns the table.
    guarded = []
    for _spec, source in doctypes.values():
        guarded.extend(validating_functions(source))

    findings = []

    for doctype, (spec, source) in sorted(doctypes.items()):
        for field in spec.get("fields", []):
            fieldname = field.get("fieldname")
            if field.get("fieldtype") not in NUMERIC:
                continue
            if (doctype, fieldname) in SKIP:
                continue
            if not any(word in fieldname for word in BOUNDED):
                continue
            if field.get("read_only"):
                continue

            # Named inside a function that raises, anywhere in the app.
            validated = any(fieldname in block for block in guarded)
            if not validated:
                findings.append((doctype, fieldname, field.get("fieldtype")))

    return findings


def main():
    quiet = "--quiet" in sys.argv
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    findings = scan(root)

    if findings:
        print(f"{len(findings)} numeric field(s) with no range validation:\n")
        for doctype, fieldname, fieldtype in findings:
            print(f"  {doctype:28} {fieldname:26} {fieldtype}")
        print("\nAdd a frappe.throw in validate(), or add to SKIP with a reason.")
        return 1

    if not quiet:
        print("No unvalidated bounded numeric fields.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
