# CAD skills and weekly review app
This branch holds the know-how, data views and app for the carrier adherence
(CAD) use case. The transportation control tower app from `main` is unchanged
and described at the end.

| Folder | Holds |
|---|---|
| `entrypoints/` | Rules and routing, one per hub |
| `semantic/` | How to use the CAD data, and which metric views hold it |
| `guided-analytics/` | The weekly review and the investigation of one loss |
| `action/` | Contact, remind, escalate and close, each with its limits |
| `knowledge/` | Terms, causes, loss patterns and contact rules |
| `use-cases/` | How CAD combines the skills, and its stage |
| `databricks/` | Base views, metric views, decision table and grants |
| `apps/cad/` | The Databricks App |
| `environments/`, `templates/`, `schemas/`, `tools/`, `tests/` | Releases, starters and checks |
| `docs/` | Standards, runbooks, decisions and how this was built |

**Which file for what?** If a person or model reads it to reason, use Markdown.
If software must enforce it, use YAML. Never write the same fact in both.

## Start
```
pip install -r requirements-dev.txt
python tools/validate.py          # check every skill
python tools/build_catalogue.py   # refresh catalogue.json
python tools/build_app.py         # copy the skills into the app
python -m pytest -q tools/tests tests
```
- Install and deploy: `docs/runbooks/deploy-databricks-app.md`
- How it was built: `docs/how-it-was-built.md`
- What each part of the design became: `docs/component-map.md`

## Status
Every skill is a draft and the app is in its shadow stage: it sends nothing.
`TO_SET` marks a value a named person must supply. A skill cannot be released
while one remains.

## Never put here
Passwords, real carrier rates, contacts or messages.

---

# Danish Enterprise transportation app

This repository includes a Streamlit dashboard for the Databricks transportation
and freight tables.

## Run locally

```bash
python -m pip install -r requirements.txt
export DATABRICKS_HOST="https://dbc-649921fc-77b6.cloud.databricks.com"
export DATABRICKS_WAREHOUSE_ID="ccc52a5a4f431d3e"
streamlit run app.py
```

For local personal access token authentication, also set `DATABRICKS_TOKEN`.
Without that token, the app uses the Databricks SDK's configured authentication.

Optional settings:

- `DATABRICKS_HTTP_PATH` can be used instead of `DATABRICKS_WAREHOUSE_ID`.
- `DATABRICKS_CATALOG` defaults to `danishenterprise`.
- `DATABRICKS_SCHEMA` defaults to `danishenterprise`.

In Databricks Apps, make the SQL warehouse available to the app's run-as
identity and configure the workspace host and warehouse ID as environment
variables. The app identity also needs `USE CATALOG`, `USE SCHEMA`, and `SELECT`
privileges on the source tables. `app.yaml` declares the Streamlit startup
command. The current warehouse tables use prefixes such as
`transportation_load` and `order_to_delivery_delivery`; `app.py` maps the
dashboard's logical names to those physical names.
