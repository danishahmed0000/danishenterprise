"""Runs the checks in checks.yaml for one case and numbers the evidence."""

FOUND, CLEAR, NO_DATA = "found", "clear", "no data"


def n(value):
    """Whole numbers without decimals, others with up to two."""
    return f"{float(value):.2f}".rstrip("0").rstrip(".")


def loads_(value):
    return f"{n(value)} load" + ("" if n(value) == "1" else "s")


def investigate(case, frames, checks, reasons):
    weeks = set(case.weeks)
    adherence, tenders, cost = frames["adherence"], frames["tenders"], frames["cost"]
    out = [{"id": "E1", "check": "gap", "asks": "How large is the gap?", "status": FOUND, "cause": None,
            "text": f"Expected {loads_(case.expected_loads)} over {case.weeks_open} week{'' if case.weeks_open == 1 else 's'}, "
                    f"moved {n(case.contract_loads)} at contract, gap {n(case.gap_loads)}."}]

    def add(check, status, text, **extra):
        out.append({"id": f"E{len(out) + 1}", "check": check, "asks": checks[check]["asks"], "status": status,
                    "cause": checks[check]["cause"] if status == FOUND else None, "text": text, **extra})

    offers = tenders[(tenders["lane"] == case.lane) & (tenders["carrier"] == case.carrier) & tenders["week"].isin(weeks)]
    lane_offers = tenders[(tenders["lane"] == case.lane) & tenders["week"].isin(weeks)]
    offered, accepted, rejected, expired = (int(offers[c].sum()) for c in
                                            ("offered_loads", "accepted_loads", "rejected_loads", "expired_loads"))
    facts = {"offered": offered, "accepted": accepted, "rejected": rejected, "expired": expired}
    if lane_offers.empty:
        add("tender-answers", NO_DATA, "No tender records for this lane in these weeks.")
        add("not-offered", NO_DATA, "No tender records, so offers cannot be compared with the allocation.")
    else:
        if rejected or expired:
            codes = offers[offers["rejected_loads"] > 0].groupby("reason")["rejected_loads"].sum()
            said = "; ".join(f"{reasons.get(c, {}).get('says', 'reason ' + str(c))} ({n(k)})" for c, k in codes.items())
            text = f"Offered {offered}, accepted {accepted}, rejected {rejected}, no answer in time {expired}."
            add("tender-answers", FOUND, text + (f" Reasons given: {said}." if said else ""),
                groups=sorted({reasons[c]["group"] for c in codes.index if c in reasons}))
        else:
            add("tender-answers", CLEAR, f"Offered {loads_(offered)}, all accepted."
                if offered else "The carrier was offered no loads, so it rejected none.")
        short = case.expected_loads - offered
        status = FOUND if short >= checks["not-offered"]["minimum_loads"] else CLEAR
        add("not-offered", status, f"Offered {loads_(offered)} against {n(case.expected_loads)} expected.")

    loads = cost[(cost["lane"] == case.lane) & cost["week"].isin(weeks)]
    spot = int(loads["spot_loads"].sum())
    missing = int(loads["loads_without_invoice"].sum())
    note = f" No invoice yet for {loads_(missing)}." if missing else ""
    if spot:
        add("spot-use", FOUND, f"Bought as spot on the lane: {loads_(spot)}, "
            f"{n(case.lane_spot_extra_cost_eur)} EUR above contract.{note}")
    else:
        add("spot-use", CLEAR, f"No spot loads on the lane.{note}")

    main = loads[loads["main_carrier"].notna()]
    if main.empty:
        add("rate-setup", NO_DATA, "No main carrier is on file for the lane.")
    else:
        bad = main[main["rate_check"] != "Rate found"]
        if bad.empty:
            add("rate-setup", CLEAR, "The main carrier has a valid rate for the equipment used on every load.")
        else:
            parts = "; ".join(f"{k.lower()} ({loads_(v)})" for k, v in bad.groupby("rate_check")["loads"].sum().items())
            kit = ", ".join(sorted(set(bad["equipment"].astype(str))))
            add("rate-setup", FOUND, f"Main carrier's rate for equipment {kit}: {parts}.")

    lane = adherence[adherence["lane"] == case.lane].groupby("week")["all_loads"].sum()
    before = lane[lane.index < min(weeks)]
    needed = checks["volume"]["minimum_earlier_weeks"]
    if len(before) < needed:
        add("volume", NO_DATA, f"Earlier weeks with loads: {len(before)}. The check needs {needed}.")
    else:
        now, then = lane[lane.index.isin(weeks)].mean(), before.mean()
        status = FOUND if now >= checks["volume"]["ratio_at_least"] * then else CLEAR
        add("volume", status, f"The lane moved {n(now)} loads a week, against {n(then)} before.")
    return out, facts
