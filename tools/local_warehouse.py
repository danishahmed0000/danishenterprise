"""Run the CAD SQL on the sample rows in this repository, without Databricks.

It loads insert_300_rows_databricks.sql into DuckDB, creates the base views and
reads the metric view files to work out each MEASURE(). For tests and local
use only: it proves the logic, not that Databricks accepts the files.
"""
import re
from functools import lru_cache
from pathlib import Path

import duckdb
import sqlglot
import yaml

ROOT = Path(__file__).resolve().parent.parent
PREFIX = "danishenterprise.danishenterprise."
NAMES = {"load": "transportation_load", "dim_carrier": "cad_carrier_name", "tender": "transportation_tender",
         "lane_allocation": "freight_cost_lane_allocation", "tariff": "freight_cost_tariff",
         "freight_invoice": "freight_cost_freight_invoice"}


def _type(column):
    if column.endswith("_datetime"):
        return "TIMESTAMP"
    if column.endswith("_date"):
        return "DATE"
    if column.startswith("is_"):
        return "BOOLEAN"
    if column.endswith(("_eur", "_pct", "_currency", "_hours")):
        return "DOUBLE"
    return "INTEGER" if column in ("allocation_rank", "tender_sequence") else "VARCHAR"


def metric_view(path):
    text = path.read_text(encoding="utf-8")
    name = re.search(r"VIEW\s+(\S+)", text).group(1).split(".")[-1]
    return name, yaml.safe_load(re.search(r"\$\$(.*)\$\$", text, re.S).group(1))


class LocalWarehouse:
    def __init__(self, load_rows=True):
        self.db = duckdb.connect()
        self.metrics = dict(metric_view(f) for f in sorted((ROOT / "databricks/metric-views").glob("*.sql")))
        # Stands in for the metric view that exists only in Databricks.
        self.metrics["transportation_load_metric_view"] = {"source": "transportation_load", "measures": []}
        self.metrics["cad_carrier_name"] = {"source": "cad_carrier_name", "measures": []}
        if load_rows:
            self._load()
            self.create_views()

    def _load(self):
        text = (ROOT / "insert_300_rows_databricks.sql").read_text(encoding="utf-8")
        for table, columns, rows in re.findall(r"INSERT INTO `(\w+)` \((.*?)\) VALUES\n(.*?);\n", text, re.S):
            if table in NAMES:
                names = re.findall(r"`(\w+)`", columns)
                spec = ", ".join(f"{n} {_type(n)}" for n in names)
                self.db.execute(f"CREATE TABLE IF NOT EXISTS {NAMES[table]} ({spec})")
                self.db.execute(f"INSERT INTO {NAMES[table]} VALUES {rows}")

    def create_views(self):
        for f in sorted((ROOT / "databricks/base-views").glob("*.sql")):
            self.db.execute(self._translate(f.read_text(encoding="utf-8")))

    @staticmethod
    def _translate(sql):
        return sqlglot.transpile(sql.replace(PREFIX, ""), read="databricks", write="duckdb")[0]

    def query(self, sql, parameters=()):
        """Run the exact SQL text the app would send to Databricks."""
        sql = sql.replace("`", "").replace(PREFIX, "")
        view = re.search(r"FROM (\w+)", sql).group(1)
        model = self.metrics[view]
        exprs = {m["name"]: m["expr"] for m in model["measures"]}
        sql = re.sub(r"MEASURE\((\w+)\)", lambda m: f"({exprs[m.group(1)]})", sql)
        sql = sql.replace(f"FROM {view}", f"FROM {model['source'].split('.')[-1]}")
        return self.db.execute(self._translate(sql), list(parameters)).df()


@lru_cache(maxsize=1)
def shared():
    return LocalWarehouse()
