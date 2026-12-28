# CAD weekly review app
Streamlit app for Databricks Apps. It reads four metric views and the skills in
`skills/`, and sends nothing.

| File | Does |
|---|---|
| `app.py` | Pages |
| `cad/skills.py` | Reads the packaged skills |
| `cad/data.py` | Queries the metric views named in the binding |
| `cad/rules.py` | Applies the loss rule and case IDs |
| `cad/checks.py` | Runs the checks and numbers the evidence |
| `cad/explain.py` | Words the findings; refuses unsupported statements |
| `cad/actions.py` | Next step, drafts, approval limits, decision record |
| `cad/report.py` | HTML report |
| `skills/` | Generated copy. Do not edit |

## Try it on the sample rows, without Databricks
From the repository root:
```
pip install -r requirements-dev.txt
cd apps/cad
CAD_BACKEND=local streamlit run app.py
```
To deploy, see `docs/runbooks/deploy-databricks-app.md`.
