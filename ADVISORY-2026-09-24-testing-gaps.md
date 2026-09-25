# ADVISORY — testing gaps found in ZikEco, 24 September 2026

**No code in this repository has been changed.** Numbers below were measured from *this* repo.

ZikEco spent 24 September putting every form, every print format and every emission factor
through a real site. Nearly everything it found was invisible to a green test suite, and every
one of the patterns is portable. This repository has **7 forms**, **8
child tables** and **1 print formats**.

## 1. Exercise every form, not just the ones with a scenario (B171)

Hand-writing a scenario per form is unmaintainable and mostly asserts nothing a regulator cares
about. ZikEco used three tiers instead, with **every** form in exactly one: **A** source-anchored
(a regulator publishes the number), **B** exercised (a realistic record built *from the form's own
meta*, then saved, submitted, listed and printed), **C** excluded *with a written reason*.
100% = A + B + C, and C has to argue for itself.

Tier B needs no scenario, because these hold for any record:

1. **the form is fillable — it saves with its own mandatory fields alone**;
2. every stored Select value is inside its option list;
3. a submittable document submits and carries `amended_from`;
4. it comes back in its own list view;
5. its print format renders.

Invariant 1 found a ZikEco form **nobody could save**: a field marked `reqd` *and* `read_only`
with nothing writing it. There is no value a person can type into a read-only field. Unit tests
never notice, because they set the field directly in Python.

Three more forms demanded things in `validate()` that they never marked on the form — an
attachment, a rollback plan, a date. The user fills in everything the form asks for and is still
refused. Use `reqd` or `mandatory_depends_on` so the form says so up front.
This repo has **1** field(s) marked `reqd` and `read_only`; each is worth confirming something writes it before insert.

## 2. Render every print format from a real record (B170)

A print format is the one artefact a regulator or an auditor physically holds, and it is the
least likely thing to be covered: the PDF is built by wkhtmltopdf from a Jinja template at
request time, so a template that raises, or renders a blank page, looks exactly like a passing
unit suite. Nothing imports it.

ZikEco rendered all 23 for the first time on 24 Sep. One threw **HTTP 417**. The static check
that failure prompted — read each format's HTML, test every `doc.<field>` against the DocType's
meta — found **41 more, across 13 formats**. The others were invisible because the bad reference
sat inside a branch that particular record did not take.

```python
for fieldname in set(re.findall(r"\bdoc\.([a-zA-Z_]\w*)", fmt["html"])):
    assert meta.has_field(fieldname)   # allowlist workflow_state: Frappe injects it
```

Three kinds came out of the 42: plain renames; **fields that moved and left the template
behind** (a refactor must grep the print formats); and one real product gap wearing a typo's
clothes — the OSHA 300A poster asked for five columns of the regulator's own form that the
DocType did not have.

**This repo ships 1 print format(s).** See also the separate
`ADVISORY-print-formats-2026-09-24.md`: a corrected format does not reach a site that already
holds the record, because `migrate` will not re-import it.

## 4. Two things that made all of this invisible

**A check that cannot fail.** Two of ZikEco's new static checks were green and worthless: one
searched the DocType's own JSON, where the field name always appears; another searched every
`.py` in the app and found the nightly job that fills the field, passing the very defect it was
written for. **Mutation-check every check**: reintroduce the defect exactly as it shipped, watch
it go red, then remove it.

**A fresh-site gate is structurally blind to drift.** It builds a new site, where everything
imports at install. It cannot see a stale record on a long-lived site, and it never will — the
same blind spot as B154's Custom DocPerm. Some checks have to run against a **live** site.

## Suggested order

1. Render every print format from a real record on a live site. It is an afternoon and it finds
   things immediately.
2. Add the static `doc.<field>` check, and mutation-check it.
3. Build the tier-B sweep: it is one script, driven by each form's own meta.
4. Confirm nothing is `reqd` + `read_only` without something writing it before insert.
