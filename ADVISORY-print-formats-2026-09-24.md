# ADVISORY — a changed print format never reaches a live site

**Raised from ZikEco, 24 September 2026. No code in this repository has been changed.**

## What happened

Twelve ZikEco print formats were corrected — 42 references to fields that do not exist on their
DocType, each of which throws at render time. The fresh-site gate was green. CI was green. The
commit was deployed to Frappe Cloud, and *confirmed* deployed, because another change in the
same commit was demonstrably live.

The site went on returning **HTTP 417**:

> `Error in print format on line 34: 'AbatementProject object' has no attribute 'ze_investment_usd'`

The `Print Format` record still held **three-month-old HTML**. **`bench migrate` does not
re-import a standard Print Format whose record already exists.** Every corrected format was still
broken on the deployed site — and on the developer's own bench, which read the stale copy too.

## Why every check was green

* a **static** check that reads the print format **files** is correct and irrelevant;
* the **fresh-site gate** builds a new site, where the import happens at install, so it is
  structurally unable to see this — the same blind spot as B154's Custom DocPerm;
* only **rendering against the live record** found it.

## This repository's exposure

**One print format, not reconciled** — a test certificate is the
document the client actually receives.

None of the `import_file_by_path` calls already in this repo cover print formats — they
force-import hub pages, workspaces or sidebars.

## What ZikEco did

1. `zikeco/setup/print_formats.py::sync_print_formats()` walks the app's own
   `*/print_format/<name>/<name>.json` files and force-imports each:

   ```python
   from frappe.modules.import_file import import_file_by_path
   import_file_by_path(path, force=True, pre_process=None, reset_permissions=False)
   ```

   A customer's own format, and any standard one they have edited into a copy, is untouched.
2. Called from **`after_migrate` and `after_sync`**, plus a **new `_vN` patch**, because
   `after_migrate` does not run on Frappe Cloud and a patch runs once by name.
3. A test asserts the **stored** html equals the shipped file, so drift fails in the suite
   instead of at render time. Mutation-checked by putting the old HTML back into the record.

## The general rule

**A changed declaration does not reach a live site on its own.** This is the fourth costume of
one fact in this portfolio: B153's `is_standard` dashboards, B162's bench-versus-site, nine
`sync_sidebar_*` patches, and now print formats. Anything the app ships **as a record** —
print formats, dashboards, charts, workspaces, sidebars, notifications, reports, workflows —
needs declaration **+** an idempotent reconciler on both hooks **+** a new patch.

## Worth doing first

Render every print format to PDF from a real record on a **live** site and keep the files.
ZikEco did that for the first time on 24 Sep and one format failed immediately; the static check
that failure prompted found forty-one more.


---

# Addendum, 24 September 2026 — the code to copy

Kamran asked that this be issued as an advisory rather than applied here. Everything below is
working code from ZikEco, verified on a live site: the format that had returned **HTTP 417** all
day returned a real 14,966-byte PDF after the reconciler ran, and the site's own Patch Log
confirmed it. Change `"lab_management"` to this app's name and it should drop in.

## 1. `lab_management/setup/print_formats.py`

```python
"""Re-import the app's standard Print Formats onto a site that already has them.

`migrate` does not re-import a standard Print Format whose record already
exists, so a corrected format never reaches a live site. Same shape as B153's
is_standard dashboards. Only formats THIS app ships are touched, so a
customer's own format is left alone.
"""

import os

import frappe
from frappe.modules.import_file import import_file_by_path


def _shipped_paths():
    app = frappe.get_app_path("lab_management")
    for root, _dirs, files in os.walk(app):
        if os.path.basename(os.path.dirname(root)) != "print_format":
            continue
        for filename in files:
            if filename.endswith(".json") and filename[:-5] == os.path.basename(root):
                yield os.path.join(root, filename)


def sync_print_formats() -> dict:
    if not frappe.db.table_exists("Print Format"):
        return {"synced": 0}

    synced, failed = 0, []
    for path in sorted(_shipped_paths()):
        try:
            import_file_by_path(path, force=True, pre_process=None,
                                reset_permissions=False)
            synced += 1
        except Exception as exc:
            failed.append(f"{os.path.basename(path)}: {exc}")
            frappe.log_error(f"Print format sync failed for {path}: {exc}",
                             "Print Format Sync")

    frappe.db.commit()
    print(f"[lab_management] Print format sync: {synced} synced, {len(failed)} errors.")
    for line in failed:
        print("    " + line)
    return {"synced": synced, "errors": failed}
```

## 2. `hooks.py` — BOTH hooks

```python
after_migrate = [
    ...,
    "lab_management.setup.print_formats.sync_print_formats",
]
after_sync = [
    ...,
    "lab_management.setup.print_formats.sync_print_formats",
]
```

`after_sync` matters as much as `after_migrate`: `after_install` runs **before**
`sync_fixtures`, and `after_migrate` **does not run on Frappe Cloud at all**.

## 3. A patch, because `after_migrate` does not run on Frappe Cloud

`lab_management/patches/v1_0/sync_print_formats_v1.py`:

```python
from lab_management.setup.print_formats import sync_print_formats


def execute():
    sync_print_formats()
```

Add the line to `patches.txt` **in the same commit**. A patch runs once, by name — so any
*later* change to a print format needs a new `_v2`, exactly like the `sync_sidebar_*` series.

## 4. The test that would have caught it

The static check that reads the **files** was green, and the fresh-site gate was green, because
it builds a new site where everything imports at install. Only the **stored** record shows drift:

```python
def test_the_stored_print_format_is_the_one_this_app_ships(self):
    stale = []
    for path, fmt in _print_formats():          # the app's own */print_format/<n>/<n>.json
        name = fmt.get("name")
        if not name or not frappe.db.exists("Print Format", name):
            continue
        stored = frappe.db.get_value("Print Format", name, "html") or ""
        if stored.strip() != (fmt.get("html") or "").strip():
            stale.append(name)
    self.assertEqual(sorted(stale), [],
                     "the site holds different HTML from the file this app ships")
```

**Mutation-check it** before trusting it: put the old HTML back into the record alone
(`UPDATE \`tabPrint Format\` SET html = ...`), watch the test go red, then re-sync.

## 5. Verify on the site, not the dashboard

```bash
curl -s -b cookies -G "$SITE/api/method/frappe.utils.print_format.download_pdf" \
  --data-urlencode "doctype=<DocType>" --data-urlencode "name=<record>" \
  --data-urlencode "format=<Print Format>" -o out.pdf -w '%{http_code} %{size_download}\n'
```

**HTTP 417** is Frappe's code for an exception during PDF generation. A 200 with a `%PDF`
header and more than ~4 KB is a real document; anything smaller is a blank page.

## 6. This repository: 1 print format(s)

the test certificate the client receives
