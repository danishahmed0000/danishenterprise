# From the weekly loss analysis design to this repository

## Reusable components
| Design component | Where it is | State |
|---|---|---|
| C01 Get the approved skill | `tools/build_app.py`, `apps/cad/cad/skills.py` | Built; all skills are still drafts |
| C02 Get data | `databricks/`, `apps/cad/cad/data.py` | Built |
| C03 Check the rules | `rules.yaml`, `apps/cad/cad/rules.py` | Built; trial values |
| C04 Get supporting evidence | `checks.yaml`, `apps/cad/cad/checks.py` | Built |
| C05 Get related messages | None | Not built: no message source yet |
| C06 Ask for missing information | "What we do not know" in the app | Shows questions; sends none |
| C07 Understand the findings | `loss-investigation`, `apps/cad/cad/explain.py` | Built; model optional |
| C08 Format the report | `report-template.md`, `apps/cad/cad/report.py` | Built |
| C09 Update the case | `databricks/ledger/`, `apps/cad/cad/actions.py` | Case ID and decision record built; switched off |
| C10 Get similar past cases | `loss-patterns` describes the rule | Not built: no confirmed cases exist yet |

## Steps of the analysis
| Step | In the app |
|---|---|
| Start the review | Choose a closed week |
| Pick the few lanes that matter most | "Start with", ranked by spot extra cost |
| Notice the mismatch | Expected against contract loads |
| Link the gap to spot spend | Check E4 |
| Check how the contract is used | Numbers by week |
| Look at equipment and rates | Check E5 |
| Rule out higher volume | Check E6; needs four earlier weeks |
| Key user confirms the cause | Named under each possible cause; done by a person |
| Create the report | Download the report |
| Correct and follow up | Next step; approval needed, nothing is sent |
| Reuse the learning | Not built, see C10 |
