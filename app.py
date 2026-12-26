import logging
import os
import re
from datetime import date

import pandas as pd
import streamlit as st


logging.basicConfig(level=logging.INFO)
LOGGER = logging.getLogger("transportation_insights")

CATALOG = os.getenv("DATABRICKS_CATALOG", "danishenterprise")
SCHEMA = os.getenv("DATABRICKS_SCHEMA", "danishenterprise")
IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
TABLES = {
    "load": "transportation_load",
    "load_delivery": "transportation_load_delivery",
    "load_stop": "transportation_load_stop",
    "tender": "transportation_tender",
    "delivery": "order_to_delivery_delivery",
    "freight_invoice": "freight_cost_freight_invoice",
}

PROMPTS = {
    "Which carriers have the lowest on-time delivery rate?": "carriers",
    "Which lanes have the highest freight cost per load?": "lanes",
    "Where are loads spending the most time at stops?": "dwell",
    "Are spot loads associated with higher freight cost?": "spot",
    "Which loads have the highest transport emissions?": "emissions",
}
PROMPT_CHARTS = {
    "carriers": ("carrier_id", "on_time_pct"),
    "lanes": ("lane_id", "cost_per_load_eur"),
    "dwell": ("site_id", "avg_dwell_minutes"),
    "spot": ("load_type", "cost_per_load_eur"),
    "emissions": ("load_id", "co2e_kg"),
}


def table(name):
    if not IDENTIFIER.fullmatch(CATALOG) or not IDENTIFIER.fullmatch(SCHEMA):
        raise ValueError("DATABRICKS_CATALOG and DATABRICKS_SCHEMA must be simple identifiers.")
    actual_name = TABLES.get(name)
    if actual_name is None:
        raise ValueError("Invalid table name.")
    return f"`{CATALOG}`.`{SCHEMA}`.`{actual_name}`"


def sql_connection():
    from databricks import sql
    from databricks.sdk import WorkspaceClient

    workspace = WorkspaceClient()
    host = workspace.config.host or os.getenv("DATABRICKS_HOST")
    if not host:
        raise RuntimeError("Databricks workspace host is not configured.")
    warehouse_id = os.getenv("DATABRICKS_WAREHOUSE_ID")
    http_path = os.getenv("DATABRICKS_HTTP_PATH")
    if not http_path and warehouse_id:
        http_path = f"/sql/1.0/warehouses/{warehouse_id}"
    if not http_path:
        raise RuntimeError("Set DATABRICKS_WAREHOUSE_ID or DATABRICKS_HTTP_PATH.")

    connection_options = {
        "server_hostname": host.removeprefix("https://").rstrip("/"),
        "http_path": http_path,
    }
    token = os.getenv("DATABRICKS_TOKEN")
    if token:
        connection_options["access_token"] = token
    else:
        connection_options["credentials_provider"] = lambda: workspace.config.authenticate
    return sql.connect(**connection_options)


def query_frame(connection, statement, parameters=None):
    with connection.cursor() as cursor:
        cursor.execute(statement, parameters or [])
        rows = cursor.fetchall()
        columns = [column[0] for column in cursor.description]
    return pd.DataFrame(rows, columns=columns)


def load_predicate(start_date, end_date, flow, carrier_id=None, lane_id=None, alias="l"):
    clauses = [f"{alias}.dispatch_date BETWEEN ? AND ?"]
    parameters = [start_date, end_date]
    if flow != "All":
        clauses.append(f"{alias}.load_flow = ?")
        parameters.append(flow)
    if carrier_id:
        clauses.append(f"{alias}.carrier_id = ?")
        parameters.append(carrier_id)
    if lane_id:
        clauses.append(f"{alias}.lane_id = ?")
        parameters.append(lane_id)
    return " AND ".join(clauses), parameters


def filtered_query(connection, select_sql, start_date, end_date, flow, carrier_id=None, lane_id=None):
    predicate, parameters = load_predicate(start_date, end_date, flow, carrier_id, lane_id)
    return query_frame(connection, select_sql.format(predicate=predicate), parameters)


def prompt_query(connection, prompt, start_date, end_date, flow, carrier_id, lane_id):
    predicate, parameters = load_predicate(start_date, end_date, flow, carrier_id, lane_id)
    queries = {
        "carriers": f"""
            SELECT l.carrier_id,
                   COUNT(DISTINCT ld.delivery) AS deliveries,
                   ROUND(100.0 * AVG(CASE WHEN d.is_on_time_window THEN 1.0 ELSE 0.0 END), 1) AS on_time_pct
            FROM {table('load')} l
            JOIN {table('load_delivery')} ld ON ld.load_id = l.load_id
            JOIN {table('delivery')} d ON d.delivery = ld.delivery
            WHERE {predicate} AND d.actual_arrival_datetime IS NOT NULL
            GROUP BY l.carrier_id
            ORDER BY on_time_pct ASC, deliveries DESC
            LIMIT 15
        """,
        "lanes": f"""
            SELECT l.lane_id, COUNT(DISTINCT l.load_id) AS loads,
                   ROUND(SUM(COALESCE(fi.invoice_total_eur, 0)) / COUNT(DISTINCT l.load_id), 2) AS cost_per_load_eur
            FROM {table('load')} l
            LEFT JOIN {table('freight_invoice')} fi ON fi.load_id = l.load_id
            WHERE {predicate}
            GROUP BY l.lane_id
            ORDER BY cost_per_load_eur DESC
            LIMIT 15
        """,
        "dwell": f"""
            SELECT s.stop_type, s.site_id, COUNT(*) AS stops,
                   ROUND(AVG(s.dwell_minutes), 1) AS avg_dwell_minutes
            FROM {table('load_stop')} s
            JOIN {table('load')} l ON l.load_id = s.load_id
            WHERE {predicate} AND s.dwell_minutes IS NOT NULL
            GROUP BY s.stop_type, s.site_id
            ORDER BY avg_dwell_minutes DESC
            LIMIT 15
        """,
        "spot": f"""
            SELECT l.is_spot, COUNT(DISTINCT l.load_id) AS loads,
                   ROUND(SUM(COALESCE(fi.invoice_total_eur, 0)) / COUNT(DISTINCT l.load_id), 2) AS cost_per_load_eur,
                   ROUND(AVG(l.co2e_kg), 1) AS avg_co2e_kg
            FROM {table('load')} l
            LEFT JOIN {table('freight_invoice')} fi ON fi.load_id = l.load_id
            WHERE {predicate}
            GROUP BY l.is_spot
            ORDER BY l.is_spot DESC
        """,
        "emissions": f"""
            SELECT l.load_id, l.lane_id, l.carrier_id,
                   ROUND(l.co2e_kg, 1) AS co2e_kg,
                   ROUND(l.co2e_kg / NULLIF(l.gross_weight_kg, 0), 4) AS co2e_per_kg
            FROM {table('load')} l
            WHERE {predicate}
            ORDER BY l.co2e_kg DESC
            LIMIT 15
        """,
    }
    frame = query_frame(connection, queries[PROMPTS[prompt]], parameters)
    return frame


def main():
    st.set_page_config(page_title="Transportation Control Tower", page_icon="🚚", layout="wide")
    st.title("Transportation Control Tower")
    st.caption("Explore delivery reliability, carrier performance, freight spend, utilization, and emissions.")

    if not IDENTIFIER.fullmatch(CATALOG) or not IDENTIFIER.fullmatch(SCHEMA):
        st.error("Catalog and schema must be valid SQL identifiers.")
        st.stop()

    st.caption(f"Source: `{CATALOG}.{SCHEMA}`")

    try:
        connection = sql_connection()
        with connection:
            carriers = query_frame(
                connection,
                f"SELECT DISTINCT carrier_id FROM {table('load')} "
                "WHERE carrier_id IS NOT NULL ORDER BY carrier_id",
            )
            carrier_options = {"All carriers": None}
            carrier_options.update(
                {f"Carrier {row.carrier_id}": row.carrier_id for row in carriers.itertuples(index=False)}
            )
            lanes = query_frame(
                connection,
                f"SELECT DISTINCT lane_id FROM {table('load')} "
                "WHERE lane_id IS NOT NULL ORDER BY lane_id",
            )
            lane_options = {"All lanes": None}
            lane_options.update(
                {f"Lane {row.lane_id}": row.lane_id for row in lanes.itertuples(index=False)}
            )

            st.subheader("Filters")
            with st.container(border=True):
                filter_columns = st.columns([1.7, 1, 1, 1])
                with filter_columns[0]:
                    date_range = st.date_input(
                        "Timeline (dispatch date)",
                        value=(date(2026, 1, 1), date(2026, 12, 31)),
                        min_value=date(2020, 1, 1),
                        max_value=date(2035, 12, 31),
                    )
                with filter_columns[1]:
                    flow = st.selectbox("Shipment flow", ["All", "Customer", "Intersite"])
                with filter_columns[2]:
                    selected_carrier = st.selectbox("Carrier", list(carrier_options))
                with filter_columns[3]:
                    selected_lane = st.selectbox("Lane", list(lane_options))

            carrier_id = carrier_options[selected_carrier]
            lane_id = lane_options[selected_lane]
            if not isinstance(date_range, tuple) or len(date_range) != 2:
                st.info("Select both a start and end date to load the dashboard.")
                st.stop()
            start_date, end_date = date_range
            if start_date > end_date:
                st.error("The start date must be on or before the end date.")
                st.stop()

            load_filter, load_params = load_predicate(start_date, end_date, flow, carrier_id, lane_id)
            delivery_filter, delivery_params = load_predicate(
                start_date, end_date, flow, carrier_id, lane_id, alias="l"
            )

            metrics = query_frame(
                connection,
                f"""
                SELECT COUNT(DISTINCT l.load_id) AS loads,
                       ROUND(AVG(l.vehicle_fill_rate) * 100, 1) AS avg_vehicle_fill_pct,
                       ROUND(AVG(l.co2e_kg), 1) AS avg_co2e_kg_per_load,
                       ROUND(AVG((unix_timestamp(l.actual_arrival_datetime) -
                                  unix_timestamp(l.actual_departure_datetime)) / 3600.0), 1) AS avg_transit_hours
                FROM {table('load')} l
                WHERE {load_filter}
                """,
                load_params,
            )
            delivery_metrics = query_frame(
                connection,
                f"""
                SELECT ROUND(100.0 * AVG(CASE WHEN d.is_on_time_window THEN 1.0 ELSE 0.0 END), 1) AS on_time_pct,
                       ROUND(100.0 * AVG(CASE WHEN d.is_in_full THEN 1.0 ELSE 0.0 END), 1) AS in_full_pct
                FROM {table('load')} l
                JOIN {table('load_delivery')} ld ON ld.load_id = l.load_id
                JOIN {table('delivery')} d ON d.delivery = ld.delivery
                WHERE {delivery_filter} AND d.actual_arrival_datetime IS NOT NULL
                """,
                delivery_params,
            )
            cost = query_frame(
                connection,
                f"""
                SELECT ROUND(SUM(COALESCE(fi.invoice_total_eur, 0)) /
                             NULLIF(COUNT(DISTINCT l.load_id), 0), 2) AS freight_cost_per_load_eur
                FROM {table('load')} l
                LEFT JOIN {table('freight_invoice')} fi ON fi.load_id = l.load_id
                WHERE {load_filter}
                """,
                load_params,
            )
            tender_metrics = query_frame(
                connection,
                f"""
                SELECT ROUND(100.0 * AVG(CASE WHEN t.tender_status = 'Accepted' THEN 1.0 ELSE 0.0 END), 1)
                       AS tender_acceptance_pct
                FROM {table('load')} l
                JOIN {table('tender')} t ON t.load_id = l.load_id
                WHERE {load_filter}
                """,
                load_params,
            )
            dwell_metrics = query_frame(
                connection,
                f"""
                SELECT ROUND(AVG(s.dwell_minutes), 1) AS avg_stop_dwell_minutes
                FROM {table('load')} l
                JOIN {table('load_stop')} s ON s.load_id = l.load_id
                WHERE {load_filter}
                """,
                load_params,
            )

            m = metrics.iloc[0]
            d = delivery_metrics.iloc[0]
            c = cost.iloc[0]
            t = tender_metrics.iloc[0]
            dwell = dwell_metrics.iloc[0]
            values = [
                ("Loads", m["loads"], "{:,.0f}"),
                ("On-time", d["on_time_pct"], "{:,.1f}%"),
                ("In-full", d["in_full_pct"], "{:,.1f}%"),
                ("Vehicle fill", m["avg_vehicle_fill_pct"], "{:,.1f}%"),
                ("Freight / load", c["freight_cost_per_load_eur"], "{:,.2f} EUR"),
                ("Avg transit", m["avg_transit_hours"], "{:,.1f} hours"),
                ("CO₂e / load", m["avg_co2e_kg_per_load"], "{:,.1f} kg"),
                ("Tender acceptance", t["tender_acceptance_pct"], "{:,.1f}%"),
                ("Avg stop dwell", dwell["avg_stop_dwell_minutes"], "{:,.1f} min"),
            ]
            for index in range(0, len(values), 3):
                kpi_cols = st.columns(3)
                for column, (label, value, value_format) in zip(kpi_cols, values[index:index + 3]):
                    column.metric(label, "—" if pd.isna(value) else value_format.format(value))

            st.subheader("Performance over time")
            daily = filtered_query(
                connection,
                f"""
                SELECT l.dispatch_date,
                       COUNT(DISTINCT l.load_id) AS loads,
                       ROUND(100.0 * AVG(
                           CASE WHEN d.actual_arrival_datetime IS NOT NULL
                                THEN CASE WHEN d.is_on_time_window THEN 1.0 ELSE 0.0 END
                           END
                       ), 1) AS on_time_pct
                FROM {table('load')} l
                LEFT JOIN {table('load_delivery')} ld ON ld.load_id = l.load_id
                LEFT JOIN {table('delivery')} d ON d.delivery = ld.delivery
                WHERE {{predicate}}
                GROUP BY l.dispatch_date
                ORDER BY l.dispatch_date
                """,
                start_date, end_date, flow, carrier_id, lane_id,
            )
            if daily.empty:
                st.info("No loads match these filters.")
            else:
                daily["dispatch_date"] = pd.to_datetime(daily["dispatch_date"]).dt.strftime("%Y-%m-%d")
                for column in ("loads", "on_time_pct"):
                    daily[column] = pd.to_numeric(daily[column], errors="coerce")
                chart_left, chart_right = st.columns(2)
                with chart_left:
                    st.markdown("**Daily shipment volume**")
                    st.line_chart(daily, x="dispatch_date", y="loads", width="stretch")
                with chart_right:
                    st.markdown("**Daily on-time performance**")
                    st.line_chart(daily, x="dispatch_date", y="on_time_pct", width="stretch")

            st.subheader("Ask the transportation data")
            prompt = st.selectbox("Choose an analysis prompt", list(PROMPTS))
            prompt_result = prompt_query(
                connection, prompt, start_date, end_date, flow, carrier_id, lane_id
            )
            if prompt_result.empty:
                st.info("No records match this prompt and the selected filters.")
            else:
                st.dataframe(prompt_result, width="stretch", hide_index=True)
                chart_label, chart_metric = PROMPT_CHARTS[PROMPTS[prompt]]
                chart_data = prompt_result.copy()
                if PROMPTS[prompt] == "spot":
                    chart_data["load_type"] = chart_data["is_spot"].map(
                        {True: "Spot", False: "Contract"}
                    ).fillna("Unknown")
                chart_data[chart_metric] = pd.to_numeric(chart_data[chart_metric], errors="coerce")
                st.bar_chart(
                    chart_data,
                    x=chart_label,
                    y=chart_metric,
                    width="stretch",
                )

            st.subheader("Recommended questions")
            st.markdown(
                "- Which carriers are consistently late, and on which lanes?\n"
                "- How do spot-load costs compare with contracted transportation?\n"
                "- Which facilities have the longest stop dwell time?\n"
                "- Where is vehicle capacity under-used, and what is the CO₂e impact?\n"
                "- Which lanes combine high freight cost with low on-time delivery?"
            )
    except Exception as error:
        LOGGER.exception("Unable to load transportation dashboard")
        st.error(f"Could not load dashboard data: {error}")
        st.info(
            "Verify the Databricks app has access to the SQL warehouse and catalog, and that "
            "DATABRICKS_WAREHOUSE_ID (or DATABRICKS_HTTP_PATH) is configured."
        )
if __name__ == "__main__":
    main()
