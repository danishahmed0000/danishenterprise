"""Reads the metric views named in the binding file. Read only."""
import os
import re
from datetime import timedelta

import pandas as pd

NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class DatabricksBackend:
    def __init__(self):
        warehouse = os.getenv("DATABRICKS_WAREHOUSE_ID")
        if not warehouse:
            raise RuntimeError("No SQL warehouse is attached to the app.")
        from databricks import sql
        from databricks.sdk.core import Config

        config = Config()
        self._connect = lambda: sql.connect(
            server_hostname=config.host.removeprefix("https://").rstrip("/"),
            http_path=f"/sql/1.0/warehouses/{warehouse}",
            credentials_provider=lambda: config.authenticate,
        )

    def query(self, sql, parameters=()):
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(sql, list(parameters))
            return pd.DataFrame(cursor.fetchall(), columns=[c[0] for c in cursor.description])

    def execute(self, sql, parameters=()):
        with self._connect() as connection, connection.cursor() as cursor:
            cursor.execute(sql, list(parameters))


class MetricViews:
    """Builds MEASURE() queries from logical names, so skills never see physical ones."""

    def __init__(self, backend, binding):
        self.backend = backend
        self.sources = binding["sources"]
        parts = binding["primary"]["resource"].split(".")
        if len(parts) != 2 or not all(NAME.match(p) for p in parts):
            raise ValueError("binding resource must be catalog.schema")
        self.schema = ".".join(f"`{p}`" for p in parts)

    def sql(self, source, dimensions, measures, filters=None):
        spec = self.sources[source]
        dims = [f"`{spec['dimensions'][d]}` AS `{d}`" for d in dimensions]
        meas = [f"MEASURE(`{spec['measures'][m]}`) AS `{m}`" for m in measures]
        where, parameters = [], []
        for name, (operator, value) in (filters or {}).items():
            if operator not in ("=", "<=", ">="):
                raise ValueError(f"operator {operator} is not allowed")
            where.append(f"`{spec['dimensions'][name]}` {operator} ?")
            parameters.append(value)
        text = f"SELECT {', '.join(dims + meas)} FROM {self.schema}.`{spec['view']}`"
        if where:
            text += " WHERE " + " AND ".join(where)
        if dims:
            text += " GROUP BY " + ", ".join(f"`{spec['dimensions'][d]}`" for d in dimensions)
        return text, parameters

    def read(self, source, dimensions, measures, filters=None):
        frame = self.backend.query(*self.sql(source, dimensions, measures, filters))
        for m in measures:
            frame[m] = pd.to_numeric(frame[m], errors="coerce").fillna(0.0)
        if "week" in frame:
            frame["week"] = pd.to_datetime(frame["week"]).dt.date
        for flag in ("has_allocation", "is_spot"):
            if flag in frame:
                frame[flag] = frame[flag].map(lambda v: str(v).lower() == "true")
        return frame

    def check_access(self):
        """Try each metric view on its own. Return {view: error text, or empty when it works}."""
        found = {}
        for source, spec in self.sources.items():
            text, parameters = self.sql(source, [next(iter(spec["dimensions"]))], [])
            try:
                self.backend.query(text + " LIMIT 1", parameters)
                found[spec["view"]] = ""
            except Exception as error:
                found[spec["view"]] = " ".join(str(error).split())[:400]
        return found

    def grants(self, client_id):
        """The commands that let the app's service principal read its views."""
        catalog = self.schema.split(".")[0]
        views = "\n".join(f"GRANT SELECT ON {'TABLE' if name == 'carriers' else 'VIEW'} {self.schema}.`{s['view']}` TO `{client_id}`;"
                          for name, s in self.sources.items())
        return (f"GRANT USE CATALOG ON CATALOG {catalog} TO `{client_id}`;\n"
                f"GRANT USE SCHEMA ON SCHEMA {self.schema} TO `{client_id}`;\n{views}")

    def latest_day(self):
        value = self.backend.query(*self.sql("adherence", [], ["latest_day"])).iloc[0, 0]
        if value is None or pd.isna(value):
            raise ValueError("the adherence metric view holds no loads")
        return pd.to_datetime(value).date()

    def carrier_names(self):
        """{carrier ID: name}. Two carriers with one name also show their ID."""
        frame = self.read("carriers", ["id", "name"], [])
        frame = frame.dropna().astype(str).drop_duplicates("id")
        frame["name"] = frame["name"].str.strip()
        frame = frame[frame["name"] != ""]
        twice = frame["name"].duplicated(keep=False)
        frame.loc[twice, "name"] = frame["name"] + " (" + frame["id"] + ")"
        return dict(zip(frame["id"], frame["name"]))

    def case_loads(self, lane, weeks):
        """The loads behind a case, from the load metric view that was already there."""
        frame = self.read("loads", ["load", "carrier", "equipment", "is_spot", "status", "dispatched"], [],
                          {"lane": ("=", lane)})
        frame["dispatched"] = pd.to_datetime(frame["dispatched"]).dt.date
        week = frame["dispatched"].map(lambda d: d - timedelta(days=d.weekday()))
        return frame[week.isin(set(weeks))].sort_values(["dispatched", "load"])

    def load_all(self):
        """The three frames every page uses."""
        return {
            "adherence": self.read("adherence", ["week", "lane", "carrier", "site", "rank", "has_allocation"],
                                   ["expected_loads", "contract_loads", "spot_loads", "gap_loads", "all_loads"]),
            "tenders": self.read("tenders", ["week", "lane", "carrier", "reason"],
                                 ["offered_loads", "accepted_loads", "rejected_loads", "expired_loads"]),
            "cost": self.read("cost", ["week", "lane", "site", "main_carrier", "equipment", "is_spot", "rate_check"],
                              ["loads", "spot_loads", "loads_without_invoice", "extra_cost_eur", "spot_extra_cost_eur"]),
        }
