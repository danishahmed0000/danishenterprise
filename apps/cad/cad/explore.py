"""Filters, totals and rule-based advice for the slice of data on screen.

All numbers here come from plain sums, so any slice adds up to the total.
Spot cost is given to the main carrier of the lane. That way each load counts once.
"""
from dataclasses import dataclass, field

import pandas as pd

ALL = "All"
MEASURES = {
    "Missed loads": ("gap", "Loads missed against allocation"),
    "Gap (%)": ("gap_pct", "Missed loads as a percentage of expected loads"),
    "Spot cost (EUR)": ("spot_eur", "Spot cost above contract, by the lane's main carrier"),
}
STEP_NAMES = {
    "contact-carrier": "Ask the carrier for the reason",
    "close-loss": "Close the case",
    "rate": "Check the rate with the key user",
    "planner": "Check with the transport planner",
    "wait": "Look again next week",
}
OUR_SIDE = ("rate", "planner")


@dataclass
class Filters:
    sites: list = field(default_factory=list)      # an empty list means all
    carriers: list = field(default_factory=list)
    statuses: list = field(default_factory=list)
    steps: list = field(default_factory=list)
    spot_only: bool = False

    def text(self, name=str):
        parts = [f"site {', '.join(self.sites)}" if self.sites else "",
                 f"carrier {', '.join(name(c) for c in self.carriers)}" if self.carriers else ""]
        return " and ".join(p for p in parts if p) or "all sites and carriers"


def step_key(case, skill, evidence):
    """One short key for the next step, so cases can be filtered and grouped by it."""
    if skill:
        return skill
    if case.status == "watch":
        return "wait"
    return "rate" if any(e["check"] == "rate-setup" and e["status"] == "found" for e in evidence) else "planner"


def facts_table(frames, weeks, sites=(), carriers=()):
    """One tidy table: week, site, carrier, lane, expected, taken, gap, spot_eur."""
    a = frames["adherence"]
    a = a[a["has_allocation"] & (a["expected_loads"] > 0) & a["week"].isin(weeks)]
    gap = a.rename(columns={"expected_loads": "expected", "contract_loads": "taken", "gap_loads": "gap"})
    gap = gap[["week", "site", "carrier", "lane", "expected", "taken", "gap"]].assign(spot_eur=0.0)
    c = frames["cost"]
    c = c[c["week"].isin(weeks) & (c["spot_extra_cost_eur"] != 0)]
    spot = c.assign(carrier=c["main_carrier"].fillna("No allocation"), spot_eur=c["spot_extra_cost_eur"],
                    expected=0.0, taken=0.0, gap=0.0)[["week", "site", "carrier", "lane", "expected", "taken", "gap", "spot_eur"]]
    parts = [p for p in (gap, spot) if not p.empty]
    table = pd.concat(parts, ignore_index=True) if parts else gap
    if sites:
        table = table[table["site"].isin(sites)]
    if carriers:
        table = table[table["carrier"].isin(carriers)]
    return table


def totals(table):
    expected, gap = float(table["expected"].sum()), float(table["gap"].sum())
    return {"expected": expected, "taken": float(table["taken"].sum()), "gap": gap,
            "gap_pct": 100 * gap / expected if expected else None, "spot_eur": float(table["spot_eur"].sum())}


def pivot(table, row, column, measure, sort_by=None):
    """Rows by columns with a total on each side. Percentages are worked out from sums, never averaged."""
    if table.empty:
        return pd.DataFrame()

    def cut(keys):
        sums = table.groupby(keys)[["expected", "gap", "spot_eur"]].sum() if keys else table[["expected", "gap", "spot_eur"]].sum().to_frame().T
        if measure == "gap_pct":
            return 100 * sums["gap"] / sums["expected"].where(sums["expected"] > 0)
        return sums[measure] if measure == "spot_eur" else sums["gap"].where(sums["expected"] > 0)

    grid = cut([row, column]).unstack(column).dropna(how="all")
    if grid.empty:
        return pd.DataFrame()
    grid = grid.reindex(sorted(grid.columns), axis=1)
    grid[ALL] = cut([row])
    grid = grid.sort_values(sort_by if sort_by in grid.columns else ALL, ascending=False, na_position="last")
    bottom = cut([column]).reindex(grid.columns[:-1])
    bottom[ALL] = cut([]).iloc[0]
    grid.loc[ALL] = bottom
    return grid.astype(float)


def filter_cases(rows, filters, site_of):
    """rows: dicts with case, step and has_spot."""
    keep = []
    for r in rows:
        c = r["case"]
        if ((filters.sites and site_of.get(c.lane) not in filters.sites)
                or (filters.carriers and c.carrier not in filters.carriers)
                or (filters.statuses and c.status not in filters.statuses)
                or (filters.steps and r["step"] not in filters.steps)
                or (filters.spot_only and not r["has_spot"])):
            continue
        keep.append(r)
    return keep


def number(value, places=1):
    text = f"{value:.{places}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


def stands_out(table, week, earlier, rows, filters, name=str):
    """Numbered facts about the slice. The advice, and any model, may use only these."""
    out = []

    def add(kind, text):
        out.append({"id": f"E{len(out) + 1}", "kind": kind, "text": text})

    now = table[table["week"] == week]
    t = totals(now)
    if not t["expected"]:
        add("none", f"No loads with an allocation for {filters.text(name)} in this week.")
    else:
        add("total", f"Missed {number(t['gap'])} of {number(t['expected'])} expected loads for {filters.text(name)}, a gap of {t['gap_pct']:.0f}%.")
        by = "carrier" if len(filters.sites) == 1 else "site"
        top = now.groupby(by)["gap"].sum().sort_values(ascending=False)
        top = top[top > 0].head(3)
        if len(top) > 1 and t["gap"]:
            add("top", f"The largest gaps by {by}: " + ", ".join(f"{name(k) if by == 'carrier' else k} ({number(v)})" for k, v in top.items())
                + f". Together {number(100 * top.sum() / t['gap'], 0)}% of the gap.")
        if earlier:
            before = totals(table[table["week"] == earlier])
            if before["expected"]:
                new, old = round(t["gap_pct"]), round(before["gap_pct"])
                word = "up from" if new > old else "down from" if new < old else "the same as"
                add("trend", f"The gap is {t['gap_pct']:.0f}%, {word} {before['gap_pct']:.0f}% the week before.")
    spot = now.groupby("lane")["spot_eur"].sum().sort_values(ascending=False)
    if not spot.empty and spot.iloc[0] > 0:
        add("spot", f"Spot loads cost {number(t['spot_eur'], 0)} EUR above contract. The most expensive lane is {spot.index[0]} with {number(spot.iloc[0], 0)} EUR.")
    active = [r for r in rows if r["case"].status in ("new", "open")]
    if active:
        ours = sum(r["step"] in OUR_SIDE for r in active)
        ask = sum(r["step"] == "contact-carrier" for r in active)
        add("sides", f"{len(active)} active cases: {ask} with a carrier rejection or no answer, {ours} where the carrier rejected nothing.")
    return out


def advice(rows, limit=3):
    """The next steps for this slice, most cases first, with the leading cases of each."""
    groups = {}
    for r in rows:
        if r["step"] != "wait":
            groups.setdefault(r["step"], []).append(r)
    ordered = sorted(groups.items(), key=lambda g: (g[0] == "close-loss", -len(g[1])))
    return [{"step": k, "title": STEP_NAMES[k], "count": len(v), "lanes": list(dict.fromkeys(r["case"].lane for r in v))[:limit]} for k, v in ordered]
