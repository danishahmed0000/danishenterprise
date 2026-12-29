# How the CAD branch was built, step by step
Built on 28 December 2026. Each step says what was done, where the result is and
how it was checked. Nothing has run on Databricks yet: step 10 covers that.

## 1. Read the inputs
- The repository: 23 documented tables, sample rows and an existing Streamlit app.
- The weekly loss analysis design: ten reusable components and a 13-step review.
- The column list of the schema, exported from the SQL Editor. It showed one
  metric view, `transportation_load_metric_view`, with load details only.

## 2. Create the branch and the folders
```
git checkout -b CAD
```
The skills structure sits at the top level. Existing files stayed as they were,
except `README.md`, which gained a new first part. The tools use
`requirements-dev.txt`, because `requirements.txt` belongs to the first app.

## 3. Look at the data before writing rules
| Found in the sample | What it led to |
|---|---|
| 300 loads, 4 to 20 January 2026 | Only closed weeks are judged |
| 28 of 98 lanes with loads have no allocation | Shown as a data gap, not a loss |
| The week of 29 December starts before the 2026 allocations | An allocation counts if valid on the Thursday |
| Most lanes move one or two loads a week | Expected loads are fractions; a minimum lane volume applies |
| 13 spot loads without a tariff | Spot is measured apart from contract |
| Rates and allocations are cut at 300 rows | "No rate found" is a question, not a fact |

## 4. Build the data layer
Three base views fix the level of detail: lane, week and carrier; load and
carrier; and load. Three metric views on top hold the measures. The existing load
metric view supplies the loads behind a case. Files: `databricks/`.

*Checked:* the views count all 300 loads once, and the total extra cost and the
spot part match the invoices.

## 5. Connect the skills to the data
`semantic/cad-carrier-adherence/bindings/databricks-app.yaml` maps each name the
skills use to a metric view column. To use another view, change that file only.

## 6. Turn the review into skills
- `weekly-allocation-review` holds the loss rule, in `rules.yaml`.
- `loss-investigation` is new. It holds the checks and the report layout.
- `loss-patterns` is new. It separates a missing rate from higher volume.
- `contact-carrier` gained a rule: if the carrier accepted every offer, do not
  write to it. The reason is then on our side.

## 7. Write the app
The app loads the skills, reads the metric views, applies the rule, runs the
checks, words the findings and prepares the next step. Code decides what is a
loss. A model may only word the findings, and its answer is refused if a number
or a source is not in the evidence. Without a model, fixed wording is used.

The app sends nothing. Decisions are recorded only when the ledger table and the
approver list are set. Both are empty now.

## 8. Package the skills with the app
```
python tools/build_app.py
```
This copies the 12 skills CAD uses into `apps/cad/skills`, with a fingerprint each.

## 9. Test
```
python tools/validate.py
python tools/build_catalogue.py --check
python tools/build_app.py --check
python -m pytest -q tools/tests tests
```
| Tested | Not tested |
|---|---|
| All 13 skills follow the schemas | The SQL on a real Databricks warehouse |
| 53 tests pass, including the app pages on the sample rows | The app deployed in Databricks Apps |
| `databricks.yml` fits the CLI 1.33.0 schema | Bundle validation against the workspace |
| Refusal of unsupported model answers, with made-up replies | A real model |
| Decisions, with a stand-in for the table | The real ledger table and sign-in |
| | The eval cases of the skills |

The tests translate the Databricks SQL to DuckDB and work out each `MEASURE()`
from the metric view file. This proves the logic, not that Databricks accepts it.

## 9a. Explorer, added on 29 December 2026
The app gained filters, a heat map and an action list. The layout was chosen
from three drawn options. Rule-based advice follows every filter; the model runs
only on a button. Two defects were fixed: long losses keep one case ID, and
findings refresh with their evidence. 66 tests pass.

## 10. Install and deploy
Follow `docs/runbooks/deploy-databricks-app.md`.

## 11. Decide before real use
1. The process owner sets the values under `approved_values` in `rules.yaml`.
2. Name the owners and fill the other `TO_SET` values.
3. Replace `@ORG` in `.github/CODEOWNERS`.
4. Load complete rates and allocations.
5. Legal and Purchasing approve the message templates.
