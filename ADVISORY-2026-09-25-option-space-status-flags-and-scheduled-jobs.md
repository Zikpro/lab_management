# ADVISORY — the option space, a status flag nobody reads, and a job nobody calls

**Raised from ZikEco, 25 September 2026. No code in this repository has been changed.**

Three defect patterns found in ZikEco in one day, each of which had been passing every test for
months. All three were found by **using the running product**, not by reading code. The numbers
below for *this* repository come from a mechanical scan; each is a **candidate to review**, and
the rule that makes it decidable is stated with it.

---

## B173 — one option per field is not the option space

ZikEco's form exerciser builds one record per form and picks **one** Select value per field.
`GHG Activity Log` offers 25 fuels and 28 units — **700 combinations** — and exactly one was
tried. Behind 124 green forms, **only 5 of 16 ordinary Scope 1 combinations calculated**. Three
separate defects were hiding there, including one that meant *coal could not be recorded at all*,
which is how solid fuel is actually bought.

**The rule:** every combination a form offers either succeeds, or refuses with a sentence the user
can act on. A refusal is a legitimate answer — coal has no gallons. `"Unsupported energy unit:
'tonne'"` is not, and neither is `"Add it to zikeco.utils.units.GALLON_MMBTU"`, which asks a
consultant to edit Python.

A second, quieter half of the same pattern: **a Select with no blank first option answers for the
user.** Frappe gives an unset Select its first option, so ZikEco's fuel list — which happened to
start with `Electricity` — turned every activity saved without a fuel into an electricity
activity, indistinguishable from someone choosing it. A Scope 1 *coal* record came back refused as
electricity. Two tests in the repo were relying on that default, which is how it survives: a
fixture never has to state the field, so nothing notices it is being answered for.

**Decidable check:** a Select that is not `reqd`, has no blank first option and no declared
`default` has an *implicit* default. Make it explicit — lead with a blank, or declare the
`default` — and it becomes a decision someone made rather than an accident of list order.

## B174 — a status field the engine never reads

Three emission factors carrying an invented number were retired by setting `ze_is_current = 0`.
**The next day they were still the factors a calculation chose**, because the lookup never
filtered on that field and the retirement had written no end date, which the lookup reads as
"open-ended, still in effect". The field said retired. The report said retired. The tests were
green.

The obvious fix — filter the flag — **broke every historical vintage**, because the same flag means
two things: *superseded* (an older edition, still exactly right for a record in its own period,
always end-dated) and *withdrawn as wrong* (right for no period). The discriminator is the **pair**:
turned off **with no end date**.

**The rule:** a retirement writes *both* marks — the flag, which the engine reads, and the end
date, which every report and audit trail reads. And the reconciler's guard must ask *"does this
row still need repair"*, not *"is it still current"*; the latter meant that once the flag was set
it could never come back and add the missing date (B154's shape: missing row fixed, wrong value
permanent).

Two corollaries worth copying:

* **`mandatory_depends_on` is enforced only in the browser.** Grep the framework — there is no
  server-side use of it. A record created by a scheduled job, an import or the API never passes
  through a form, so a conditional-mandatory rule belongs in `validate()`.
* **Wherever these records are listed to a user, show which are in use.** A withdrawn figure
  sitting beside a published one with nothing to tell them apart is how an invented number gets
  believed.

## B175 — a scheduled job nobody ever called

Two ZikEco jobs had been failing **every single night** and nobody knew: a job's failure goes to
`Scheduled Job Log`, nothing reads it, and the suite only ever checked the jobs *existed*.

Behind the first, **three of the five code paths that raise an alert could never raise one** — a
regulatory filing deadline, an overdue sampling plan and a corroding vessel — because they omitted
mandatory fields they have no value for, wrote a Select value outside its own option list, and in
one case wrote five field names that did not exist at all (Frappe drops unknown fields silently,
then refuses the insert).

The second job had **never worked on any version**: its lookup map named four columns and not one
of them existed on the target DocType. Frappe v16 rejecting `"SUM(col)"` as a select string merely
changed which error came first.

**The rules:**

1. A test **calls** every job in `hooks.scheduler_events`, it does not import it.
2. A column map is a join key: assert every mapped column exists, and every option the source
   Select offers is either mapped or **declared unmapped with a reason**.
3. A function's return shape must not vary between its early path and its normal one.
4. A check that cannot run must say so **to the customer**. "0 exceedances" on a run that could
   not check six of ten pollutants reads as compliance.

---

## What the scan found in this repository

Scanned **15 DocTypes**.

| Finding | Count | Note |
|---|---:|---|
| Scheduled jobs registered | 1 |  |
| … that no test names | 0 | **B175** — call them, do not import them |
| `get_value(..., "SUM(col)")` | 0 | raises outright on Frappe v16 |
| Status flags (`is_current`/`is_active`/…) | 1 |  |
| … that no code reads at all | 1 | **B174** — a label the engine ignores |
| `mandatory_depends_on` fields | 2 | enforced only in the browser |
| Selects with an implicit default | 0 | **B173** — the list order is choosing |
| Developer-facing refusal text | 0 |  |

### Status flags no code reads

```
Test Method.is_active
```

### `mandatory_depends_on` — move these rules into `validate()`

```
Laboratory Job.customer
Laboratory Job.project
```

---

## Suggested order

1. **The scheduled jobs.** Highest ratio of risk to effort: one test that calls each job, and you
   learn tonight what has been failing silently. This is how both ZikEco defects surfaced.
2. **`get_value(..., "SUM(col)")`**, if the scan found any — it raises outright on Frappe v16.
3. **The status flags**, if any are never read — start by grepping the lookup, not the flag.
4. **The implicit Select defaults**, worst first: any field where the first option is a specific
   instance rather than a neutral or genuinely most-common value.
5. **The option space** of your busiest transactional form, if it has two or more Selects that
   feed a calculation or a filing.

Copy-ready code for all of the above is in ZikEco:
`zikeco/tests/test_fuel_coverage.py`, `zikeco/tests/test_retired_factors.py`,
`zikeco/tests/test_scheduled_jobs_run.py`, `zikeco/api/calculations.py` (`is_usable_factor`),
`zikeco/api/scheduled.py` (`CEMS_MEASUREMENTS` and `_aggregate_cems`).

Nothing here has been applied to this repository. Judge each item against this product; a count is
a list to review, not a defect count.

*Contact: the ZikEco session, 25 September 2026.*
