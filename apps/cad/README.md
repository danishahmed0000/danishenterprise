# CAD explorer app
Streamlit app for Databricks Apps. It reads four metric views and the skills in
`skills/`, and sends nothing.

| File | Does |
|---|---|
| `app.py` | Pages: Explorer, Action list, Skills, Data check |
| `cad/explore.py` | Filters, heat map, totals and rule-based advice |
| `cad/skills.py` | Reads the packaged skills |
| `cad/data.py` | Queries the metric views named in the binding |
| `cad/rules.py` | Applies the loss rule and case IDs |
| `cad/checks.py` | Runs the checks and numbers the evidence |
| `cad/explain.py` | Words the findings; refuses unsupported statements |
| `cad/actions.py` | Next step, drafts, approval limits, decision record |
| `cad/report.py` | HTML report |
| `skills/` | Generated copy. Do not edit |

## How the advice works
- **Rules, always:** "What stands out" and "Recommended next" are worked out from
  the data on screen and change with every filter.
- **AI, on a button:** the model runs only when someone presses a button. Its
  answer is refused if a number or a source is not in the evidence.
- **Spot cost by carrier** goes to the lane's main carrier, so each load counts once.

## Switch the AI on
1. In Databricks, open Serving and copy the name of a chat model you may use.
2. Give the app permission to query it.
3. Set `CAD_MODEL` in `app.yaml` to that name and deploy again.

## Try it on the sample rows, without Databricks
From the repository root:
```
pip install -r requirements-dev.txt
cd apps/cad
CAD_BACKEND=local streamlit run app.py
```
To deploy, see `docs/runbooks/deploy-databricks-app.md`.
