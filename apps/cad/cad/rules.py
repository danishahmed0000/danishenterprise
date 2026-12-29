"""The weekly loss rule from rules.yaml. Code decides; no model takes part."""
import hashlib
from dataclasses import dataclass, field
from datetime import date, timedelta


@dataclass
class Case:
    case_id: str
    lane: str
    carrier: str
    status: str               # new | open | recovered | watch
    first_week: date
    weeks: list = field(default_factory=list)
    gap_loads: float = 0.0
    expected_loads: float = 0.0
    contract_loads: float = 0.0
    lane_spot_extra_cost_eur: float = 0.0
    trace: list = field(default_factory=list)
    carrier_name: str = ""      # set for display; the rule uses the ID

    @property
    def carrier_label(self):
        return f"{self.carrier_name} ({self.carrier})" if self.carrier_name and self.carrier not in self.carrier_name else self.carrier_name or self.carrier

    @property
    def weeks_open(self):
        return len(self.weeks)

    @property
    def gap_pct(self):
        return 100 * self.gap_loads / self.expected_loads if self.expected_loads else 0.0


def rule_values(rules):
    """Approved values when every one is set, otherwise the trial values."""
    approved = rules["approved_values"]
    if all(isinstance(v, (int, float)) for v in approved.values()):
        return dict(approved), True
    return dict(rules["trial_values"]), False


def closed_weeks(frame, latest_day):
    """Weeks whose Sunday is not after the latest day with data."""
    return [w for w in sorted(set(frame["week"]), reverse=True) if w + timedelta(days=6) <= latest_day]


def case_id(lane, carrier, first_week):
    """Same loss, same ID, every week. A return after recovery gets a new one."""
    seed = f"{lane}|{carrier}|{first_week.isoformat()}"
    return "CAD-" + hashlib.sha256(seed.encode()).hexdigest()[:8].upper()


def review(adherence, cost, values, week, look_back=8):
    """Judge every lane and carrier with an allocation, as seen in one closed week.

    The whole history is read, so a long loss keeps its first week and its case ID.
    A pair with no loads in the last `look_back` weeks is dropped.
    """
    start = week - timedelta(weeks=look_back - 1)
    data = adherence[adherence["has_allocation"] & (adherence["week"] <= week)]
    lane_loads = data.groupby(["lane", "week"])["all_loads"].sum().to_dict()
    cases = []
    for (lane, carrier), rows in data[data["expected_loads"] > 0].groupby(["lane", "carrier"]):
        if rows["week"].max() < start:
            continue
        found = _judge(lane, carrier, rows.sort_values("week"), lane_loads, values, week)
        if found:
            weeks = set(found.weeks)
            spot = cost[(cost["lane"] == lane) & cost["week"].isin(weeks)]
            found.lane_spot_extra_cost_eur = round(float(spot["spot_extra_cost_eur"].sum()), 2)
            cases.append(found)
    return cases


def _judge(lane, carrier, rows, lane_loads, v, week):
    streak, good, opened, recovered, trace, last = [], 0, None, None, [], None
    for r in rows.itertuples(index=False):
        gap = 100 * r.gap_loads / r.expected_loads
        total = lane_loads[(lane, r.week)]
        if recovered:
            streak, good, opened, recovered = [], 0, None, None
        if total < v["minimum_lane_loads"]:
            result = "too few loads to judge"
        elif gap >= v["gap_percent_at_least"] and r.gap_loads >= v["gap_loads_at_least"]:
            result, good = "gap", 0
            streak.append(r)
            if not opened and len(streak) >= v["weeks_in_a_row"]:
                opened = r.week
        elif opened:
            good = good + 1 if gap < v["recovered_gap_percent_below"] else 0
            result = "within limit" if good else "improving"
            if good >= v["recovered_weeks_in_a_row"]:
                recovered = r.week
        else:
            result, streak = "within limit", []
        last = r.week
        trace.append({"week": r.week, "lane_loads": int(total), "expected": round(r.expected_loads, 2),
                      "contract": int(r.contract_loads), "spot": int(r.spot_loads),
                      "gap": round(r.gap_loads, 2), "gap_pct": round(gap, 1), "result": result})
    if recovered:
        status = "recovered" if recovered == week else None
    elif opened:
        status = "new" if opened == week else "open"
    else:
        status = "watch" if streak and last == week and trace[-1]["result"] == "gap" else None
    if not status:
        return None
    return Case(case_id(lane, carrier, streak[0].week), lane, carrier, status, streak[0].week,
                [r.week for r in streak], round(sum(r.gap_loads for r in streak), 2),
                round(sum(r.expected_loads for r in streak), 2), sum(r.contract_loads for r in streak), 0.0, trace)


def rank(cases, rank_by):
    return sorted(cases, key=lambda c: tuple(-float(getattr(c, k)) for k in rank_by) + (c.case_id,))


def focus_lanes(cases, limit):
    """First few lanes. A lane counts once, however many of its carriers have a case."""
    lanes = []
    for c in cases:
        if c.status in ("new", "open") and c.lane not in lanes:
            lanes.append(c.lane)
    return lanes[:limit]
