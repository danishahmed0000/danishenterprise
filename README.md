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
