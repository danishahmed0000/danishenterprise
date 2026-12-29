"""CAD weekly review: a Databricks App built on the CAD skills and metric views."""
import logging
import os
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from cad.actions import Ledger, blockers, draft_first_message, next_step
from cad.checks import investigate
from cad.data import DatabricksBackend, MetricViews
from cad.explain import explain, explain_slice
from cad.explore import ALL, MEASURES, STEP_NAMES, Filters, advice, facts_table, filter_cases, pivot, stands_out, step_key, totals
from cad.report import html
from cad.rules import closed_weeks, focus_lanes, rank, review, rule_values
from cad.skills import Skills

logging.basicConfig(level=logging.INFO)
LOG = logging.getLogger("cad")
STATUS = {"new": "New", "open": "Still open", "recovered": "Recovered", "watch": "Watch"}
VIEWS = ["Explorer", "Action list", "Skills", "Data check"]
RESULT = {"found": "⚠ Found", "clear": "✓ Clear", "no data": "— No data"}

st.set_page_config(page_title="CAD explorer", page_icon="🚚", layout="wide")
st.html("<style>.block-container{padding:2.6rem 2rem 2rem} h1{font-size:2rem!important} h3{font-size:1.3rem!important} .st-key-advice{background:#fff6df;padding:1.1rem 1.2rem 1.3rem;border-radius:6px}</style>")


@st.cache_resource
def get_skills():
    return Skills()


@st.cache_resource
def get_backend():
    if os.getenv("CAD_BACKEND") == "local":          # sample rows, for development only
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
        from local_warehouse import LocalWarehouse
        return LocalWarehouse()
    return DatabricksBackend()


@st.cache_data(ttl=900, show_spinner="Reading the metric views…")
def get_frames():
    views = MetricViews(get_backend(), get_skills().binding)
    return views.latest_day(), views.load_all()


@st.cache_data(ttl=900, show_spinner=False)
def read_carrier_names():
    return MetricViews(get_backend(), get_skills().binding).carrier_names()


def carrier_names():
    """Names are for display only, so the app still works with IDs when they cannot be read."""
    try:
        return read_carrier_names()
    except Exception:
        LOG.exception("carrier names not readable")
        return {}


@st.cache_data(ttl=900, show_spinner=False)
def get_case_loads(lane, weeks):
    return MetricViews(get_backend(), get_skills().binding).case_loads(lane, weeks)


@st.cache_data(ttl=3600, show_spinner="Wording the findings…")
def get_findings(case_key, week, values, model, evidence_text, _case, _evidence):
    return explain(get_skills(), _case, _evidence, model)


def week_name(week):
    year, number, _ = week.isocalendar()
    return f"Week {number:02d}/{year} ({week:%d %b} to {week + timedelta(days=6):%d %b})"


def rule_sidebar(rules):
    values, approved = rule_values(rules)
    with st.sidebar, st.expander("Loss rule", expanded=False):
        if approved:
            st.caption("Values approved by the process owner.")
            return values, True
        st.caption("Trial values, not approved. Change them to see the effect; nothing is saved.")
        labels = [
            ("gap_percent_at_least", "Gap is at least (%)", 0.0, 100.0, 5.0),
            ("gap_loads_at_least", "Gap is at least (loads a week)", 0.0, 20.0, 0.5),
            ("weeks_in_a_row", "Weeks in a row", 1, 8, 1),
            ("minimum_lane_loads", "Lane moved at least (loads a week)", 1, 50, 1),
            ("recovered_gap_percent_below", "Recovered when gap is below (%)", 0.0, 100.0, 5.0),
            ("recovered_weeks_in_a_row", "Recovered for (weeks in a row)", 1, 8, 1),
        ]
        for key, label, low, high, step in labels:
            values[key] = st.number_input(label, low, high, type(low)(values[key]), step)
    return values, False


def case_rows(cases, frames, skills):
    """Each case with its evidence and next step."""
    rows = []
    for case in cases:
        evidence, facts = investigate(case, frames, skills.checks, skills.reasons)
        skill, why = next_step(case, facts, evidence)
        rows.append({"case": case, "evidence": evidence, "why": why, "step": step_key(case, skill, evidence),
                     "has_spot": case.lane_spot_extra_cost_eur > 0})
    return rows


def case_table(rows):
    return pd.DataFrame([{
        "Lane": r["case"].lane, "Carrier": r["case"].carrier_name or r["case"].carrier, "Status": STATUS[r["case"].status],
        "Next step": STEP_NAMES[r["step"]], "Missed": round(r["case"].gap_loads, 1), "Spot cost (EUR)": round(r["case"].lane_spot_extra_cost_eur),
        "Weeks": r["case"].weeks_open, "Carrier ID": r["case"].carrier, "Case": r["case"].case_id,
    } for r in rows])


def clear_filters():
    for key in ("f_sites", "f_carriers", "f_statuses", "f_steps"):
        st.session_state[key] = []
    st.session_state["f_spot"] = False


def pick(table_key, values, filter_key):
    """A click on a heat map row sets the matching filter."""
    chosen = st.session_state[table_key].selection.rows
    if chosen and chosen[0] < len(values):
        st.session_state[filter_key] = [values[chosen[0]]]


def open_case(case_id):
    st.session_state["view"] = "Action list"
    st.session_state["case_id"] = case_id


def filter_sidebar(frames, weeks, name):
    a = frames["adherence"]
    a = a[a["has_allocation"] & (a["expected_loads"] > 0) & a["week"].isin(weeks)]
    with st.sidebar:
        st.header("Filters")
        week = st.selectbox("Closed week", weeks, format_func=week_name, key="f_week")
        filters = Filters(
            sites=st.multiselect("Site", sorted(a["site"].unique()), key="f_sites", placeholder="All sites"),
            carriers=st.multiselect("Carrier", sorted(a["carrier"].unique(), key=name), format_func=name, key="f_carriers", placeholder="All carriers"),
            statuses=st.multiselect("Case status", list(STATUS), format_func=STATUS.get, key="f_statuses", placeholder="All"),
            steps=st.multiselect("Next step", list(STEP_NAMES), format_func=STEP_NAMES.get, key="f_steps", placeholder="All"),
            spot_only=st.toggle("Only cases with spot loads", key="f_spot"))
        st.button("Clear filters", on_click=clear_filters, width="stretch")
        st.caption("Status, next step and spot filter the cases. Week, site and carrier filter everything.")
    return week, filters


def shade(grid):
    """Blue scale by value; the total row and column stay plain."""
    inner = grid.iloc[:-1, :-1]
    top = inner.max().max() if not inner.empty else 0

    def color(frame):
        style = pd.DataFrame("", index=frame.index, columns=frame.columns)
        for r in frame.index:
            for c in frame.columns:
                value = frame.at[r, c]
                if r == ALL or c == ALL:
                    style.at[r, c] = "font-weight: 700; background-color: #f1f4fa; color: #152443"
                elif pd.notna(value) and top:
                    level = min(int(4 * value / top), 3)
                    style.at[r, c] = (f"background-color: {('#e3ebf8', '#b9cdec', '#7ea2dc', '#1f4f9c')[level]}; "
                                      f"color: {'#ffffff' if level == 3 else '#152443'}")
        return style
    return color


def page_explorer(skills, frames, rows, filters, week, weeks, name):
    shown = [w for w in weeks if w <= week][:8]
    table = facts_table(frames, shown, filters.sites, filters.carriers)
    earlier = next((w for w in shown if w < week), None)
    now, before = totals(table[table["week"] == week]), totals(table[table["week"] == earlier]) if earlier else None

    def change(key, places=1, unit=""):
        if not before or now[key] is None or before[key] is None:
            return None
        return f"{now[key] - before[key]:+.{places}f}{unit} vs week before"

    main, side = st.columns([2.1, 1], gap="medium")
    with main:
        a, b, c, d = st.columns(4)
        a.metric("Expected loads", f"{now['expected']:.0f}", change("expected", 0), delta_color="off")
        b.metric("Missed loads", f"{now['gap']:.1f}", change("gap"), delta_color="inverse")
        c.metric("Gap", "–" if now["gap_pct"] is None else f"{now['gap_pct']:.0f}%", change("gap_pct", 0, " pts"), delta_color="inverse")
        d.metric("Spot cost above contract", f"{now['spot_eur']:,.0f} EUR", change("spot_eur", 0), delta_color="inverse")

        x, y, z = st.columns(3)
        measure = x.selectbox("Show", list(MEASURES), key="x_measure")
        row = y.selectbox("Rows", ["Site", "Carrier", "Lane"], key="x_rows").lower()
        column = z.selectbox("Columns", [c for c in ("Week", "Carrier", "Site") if c.lower() != row], key="x_columns").lower()
        key, title = MEASURES[measure]
        source = table if column == "week" else table[table["week"] == week]
        grid = pivot(source, row, column, key, sort_by=week)
        st.subheader(title)
        if grid.empty:
            st.info("No loads match these filters. Clear a filter to see more.")
        else:
            names = [i for i in grid.index if i != ALL]
            styled = grid.rename(columns=lambda c: name(c) if isinstance(c, str) else f"{c.day} {c:%b}")
            if row == "carrier":
                styled = styled.rename(index=name)
            label = f"grid-{row}-{column}-{key}-{week}-{'.'.join(filters.sites)}-{'.'.join(filters.carriers)}"
            target = {"site": "f_sites", "carrier": "f_carriers"}.get(row)
            options = {"on_select": lambda: pick(label, names, target), "selection_mode": "single-row", "key": label} if target else {}
            st.dataframe(styled.style.apply(shade(grid), axis=None).format("{:.0f}" if key != "gap" else "{:.1f}", na_rep=""), placeholder="",
                         width="stretch", height=min(35 * (len(grid) + 1) + 3, 460), **options)
            st.caption(("Weeks by their Monday. " if column == "week" else f"{week_name(week)}. ")
                       + (f"Select a {row} on the left edge to filter the page. " if target else "") + "Darker means more.")
        with st.expander("Expected and taken loads by week"):
            by_week = table.groupby("week")[["expected", "taken"]].sum().reset_index()
            by_week["Week of"] = by_week["week"].map(lambda w: f"{w:%Y-%m-%d}")
            st.bar_chart(by_week.rename(columns={"expected": "Expected", "taken": "Taken at contract"}), x="Week of",
                         y=["Expected", "Taken at contract"], stack=False, color=["#b9cdec", "#152443"], y_label="Loads")

        st.subheader(f"Cases in this view ({len(rows)})")
        chosen = None
        if rows:
            listing = case_table(rows)
            event = st.dataframe(listing, hide_index=True, width="stretch", height=min(35 * (len(rows) + 1) + 3, 420),
                                 on_select="rerun", selection_mode="single-row", key=f"cases-{week}-{len(rows)}-{filters}")
            picked = event.selection.rows
            chosen = rows[picked[0]] if picked and picked[0] < len(rows) else rows[0]
            st.caption("Spot cost is for the whole lane in the case weeks. Do not add it up when a lane has two cases.")
            st.download_button("Download these cases (CSV)", listing.to_csv(index=False), f"cad-cases-{week}.csv", "text/csv")
        else:
            st.info("No cases match these filters.")

    with side, st.container(key="advice"):
        evidence = stands_out(table, week, earlier, rows, filters, name)
        steps = advice(rows)
        st.subheader("What stands out")
        for e in evidence:
            st.markdown(f"- {e['text']} [{e['id']}]")
        if steps:
            st.subheader("Recommended next")
            for s in steps:
                st.markdown(f"**{s['title']}** ({s['count']})  \n" + ", ".join(s["lanes"]))
        st.caption("Set by rules from the data on screen. It changes with every filter.")
        ai_summary(skills, evidence, steps)
        if chosen:
            case = chosen["case"]
            st.subheader(f"Lane {case.lane}")
            st.write(f"Carrier {case.carrier_name or case.carrier}. {chosen['why']}")
            for e in chosen["evidence"]:
                if e["status"] == "found":
                    st.markdown(f"- {e['text']}")
            st.button("Open this case", on_click=open_case, args=(case.case_id,), type="primary", key="open-case")


def ai_summary(skills, evidence, steps):
    """The model runs only on this button, never on a filter change."""
    model = os.getenv("CAD_MODEL", "").strip()
    wanted = (model, tuple(e["text"] for e in evidence), tuple((s["title"], s["count"]) for s in steps))
    if st.button("Ask AI for a deeper summary", disabled=not model, key="ask-ai"):
        listed = [{"step": s["title"], "cases": s["count"], "lanes": s["lanes"]} for s in steps]
        with st.spinner("Asking the model…"):
            st.session_state["ai"] = (wanted, *explain_slice(skills, evidence, listed, model))
    if not model:
        st.caption("Off: no model is set (CAD_MODEL in app.yaml).")
    saved = st.session_state.get("ai")
    if not saved:
        return
    if saved[0] != wanted:
        st.caption("The view changed. Ask again for a new AI summary.")
        return
    answer, note = saved[1], saved[2]
    if answer:
        with st.container(border=True):
            for item in answer["summary"]:
                st.markdown(f"{item['text']} [{', '.join(item['evidence'])}]")
            if answer["recommendations"]:
                st.markdown("**Recommended by AI**")
                for item in answer["recommendations"]:
                    st.markdown(f"- {item['text']} [{', '.join(item['evidence'])}]")
            for question in answer["open_questions"]:
                st.markdown(f"- Open: {question}")
    st.caption(note + (" AI can be wrong: check before you act." if answer else ""))


def page_actions(skills, rows, frames, week, values, approved, focus):
    todo = [r for r in rows if r["case"].status != "watch"]
    if not todo:
        st.info("No cases match these filters.")
        return
    ids = [r["case"].case_id for r in todo]
    names = {r["case"].case_id: f"{r['case'].lane} · {r['case'].carrier_name or r['case'].carrier}" for r in todo}
    notes = [f"{STEP_NAMES[r['step']]} · {STATUS[r['case'].status]}" for r in todo]
    if st.session_state.get("case_id") not in ids:
        st.session_state["case_id"] = ids[0]
    left, right = st.columns([1, 1.9], gap="large")
    with left:
        st.subheader(f"To do ({len(todo)})")
        st.caption("Most spot cost first. " + ("Start with: " + ", ".join(focus) if focus else ""))
        with st.container(height=820, border=False):
            st.radio("Cases", ids, format_func=names.get, captions=notes, key="case_id", label_visibility="collapsed")
    with right, st.container(height=900, border=False):
        page_case(skills, next(r["case"] for r in todo if r["case"].case_id == st.session_state["case_id"]), frames, week, values, approved)


def page_case(skills, case, frames, week, values, approved):
    st.subheader(f"Lane {case.lane}, carrier {case.carrier_label}")
    st.caption(f"{case.case_id} · {STATUS[case.status]} · {case.weeks_open} week{'' if case.weeks_open == 1 else 's'} with a gap")
    evidence, facts = investigate(case, frames, skills.checks, skills.reasons)
    model = os.getenv("CAD_MODEL", "").strip()
    asked = st.session_state.setdefault("worded", set())
    if model and case.case_id not in asked and st.button("Ask AI to word this case", key=f"word-{case.case_id}"):
        asked.add(case.case_id)
    findings, wording = get_findings(case.case_id, week, tuple(values.items()), model if case.case_id in asked else "",
                                     tuple(e["text"] for e in evidence), case, evidence)
    skill, why = next_step(case, facts, evidence)

    a, b, c, d = st.columns(4)
    a.metric("Expected loads", f"{case.expected_loads:.1f}")
    b.metric("Contract loads", int(case.contract_loads))
    c.metric("Gap", f"{case.gap_loads:.1f} loads")
    d.metric("Lane spot extra cost", f"{case.lane_spot_extra_cost_eur:,.0f} EUR")

    st.subheader("Checks")
    st.table(pd.DataFrame([{"No.": e["id"], "Question": e["asks"], "Result": RESULT[e["status"]],
                            "Evidence": e["text"]} for e in evidence]).set_index("No."))
    left, right = st.columns(2)
    with left:
        st.subheader("Possible causes")
        for item in findings["possible_causes"]:
            who = item.get("confirmed_by")
            st.markdown(f"- {item['text']} [{', '.join(item['evidence'])}]" + (f"  \n  To be confirmed by {who}." if who else ""))
        if not findings["possible_causes"]:
            st.write("The checks point to no cause.")
    with right:
        st.subheader("What we do not know")
        for question in findings["open_questions"] or ["Nothing open from the checks."]:
            st.markdown(f"- {question}")
    st.caption(wording)

    st.subheader("Numbers by week")
    st.dataframe(pd.DataFrame(case.trace).rename(columns={
        "week": "Week of", "lane_loads": "Lane loads", "expected": "Expected", "contract": "Contract", "spot": "Spot",
        "gap": "Gap", "gap_pct": "Gap (%)", "result": "Rule result"}), hide_index=True, width="stretch")

    with st.expander("Loads on this lane in the case weeks"):
        try:
            names = carrier_names()
            loads = get_case_loads(case.lane, tuple(case.weeks))
            loads.insert(1, "this carrier", loads["carrier"] == case.carrier)
            loads["carrier"] = loads["carrier"].map(lambda c: names.get(c, c))
            st.dataframe(loads, hide_index=True, width="stretch")
        except Exception:
            LOG.exception("load metric view not readable")
            st.write("The load metric view could not be read. The checks above do not depend on it.")

    st.subheader("Next step")
    st.write(why)
    draft = None
    if skill:
        st.write(f"Skill: `{skill}` {skills.version(skill)}, approval by the process owner.")
    if skill == "contact-carrier":
        draft = draft_first_message(skills, case, facts)
        st.caption("Draft message. Legal and Purchasing have not approved the template yet.")
        with st.container(border=True):
            st.text(draft)
        with st.expander("Guide for this step"):
            st.markdown(skills.body(skill))
    if skill:
        decision_buttons(skills, skill, case, facts, evidence, draft)

    basis = {"week": week, "approved": approved, "source": skills.binding["primary"]["resource"],
             "rule": ", ".join(f"{k.replace('_', ' ')} {v:g}" for k, v in values.items()),
             "skills": ", ".join(f"{s} {skills.version(s)}" for s in ("weekly-allocation-review", "loss-investigation"))}
    st.download_button("Download the report (HTML)", html(case, evidence, findings, wording, why, basis),
                       f"{case.case_id}-{week}.html", "text/html")


def decision_buttons(skills, skill, case, facts, evidence, draft):
    table = os.getenv("CAD_LEDGER_TABLE", "").strip()
    approvers = {x.strip().lower() for x in os.getenv("CAD_APPROVERS", "").split(",") if x.strip()}
    user = st.context.headers.get("X-Forwarded-Email", "")
    ledger, decided = None, set()
    if table:
        try:
            ledger = Ledger(get_backend(), table)
            decided = ledger.decided()
        except Exception:
            LOG.exception("ledger not readable")
            st.error("The decision record cannot be read, so decisions are off.")
            ledger = None
    stop = blockers(skills, skill, case, facts, user, approvers, ledger, decided)
    yes, no, _ = st.columns([1, 1, 4])
    for column, label, decision in ((yes, "Approve", "approved"), (no, "Reject", "rejected")):
        if column.button(label, disabled=bool(stop), key=f"{decision}-{case.case_id}-{skill}"):
            try:
                ledger.add(skills, skill, case, evidence, draft, decision, user)
                st.success(f"Recorded as {decision}. Nothing was sent.")
            except Exception:
                LOG.exception("decision not recorded")
                st.error("The decision was not recorded. Try again or check the app log.")
    for reason in stop:
        st.caption(f"Decision not possible: {reason}")
    st.caption("Shadow stage: this app never sends a message.")


def page_skills(skills):
    use_case = skills.use_case
    st.write(f"Use case `{use_case['name']}`, stage **{use_case['stage']}**, sending "
             f"**{'on' if use_case['send_enabled'] else 'off'}**.")
    st.dataframe(pd.DataFrame([{
        "Skill": n, "Type": skills.manifest["skills"][n]["type"], "Version": skills.version(n),
        "Status": skills.header(n)["metadata"]["status"], "Values still to set": skills.open_values(n),
    } for n in skills.names()]), hide_index=True, width="stretch")
    chosen = st.selectbox("Read a skill", skills.names())
    st.markdown(skills.body(chosen))


def page_data(skills, frames, latest, week):
    adherence, cost = frames["adherence"], frames["cost"]
    now = adherence[adherence["week"] == week]
    st.write(f"Latest dispatch date loaded: **{latest:%d %b %Y}**. Source: `{skills.binding['primary']['resource']}`.")
    st.dataframe(pd.DataFrame([
        {"Check": "Loads in the selected week", "Result": int(now["all_loads"].sum())},
        {"Check": "Lanes with loads", "Result": now["lane"].nunique()},
        {"Check": "Lanes with no allocation on file (not judged)", "Result": now[~now["has_allocation"]]["lane"].nunique()},
        {"Check": "Loads with no invoice yet", "Result": int(cost[cost["week"] == week]["loads_without_invoice"].sum())},
    ]), hide_index=True, width="stretch")
    st.subheader("Metric views in use")
    st.dataframe(pd.DataFrame([{"Used for": k, "Metric view": v["view"], "Measures": ", ".join(v["measures"].values()) or "none, load details only"}
                               for k, v in skills.binding["sources"].items()]), hide_index=True, width="stretch")


def access_help(skills, error):
    """Say which view fails and how to fix it, instead of only that something failed."""
    st.error("The metric views could not be read, so nothing is flagged.")
    st.code(" ".join(str(error).split())[:600], language=None, wrap_lines=True)
    try:
        views = MetricViews(get_backend(), skills.binding)
    except Exception:
        st.write("Attach a SQL warehouse to the app with the key `sql-warehouse`, then deploy again.")
        return
    results = views.check_access()
    st.table(pd.DataFrame([{"Metric view": v, "Result": e or "Can be read"} for v, e in results.items()]).set_index("Metric view"))
    client = os.getenv("DATABRICKS_CLIENT_ID", "")
    if any(results.values()) and client:
        st.write("If a view is missing, install it first. If access is missing, someone who may grant it runs this in the SQL Editor:")
        st.code(views.grants(client), language="sql")
        st.write("Then reload this page. No new deployment is needed.")


def main():
    skills = get_skills()
    st.title("CAD explorer")
    if os.getenv("CAD_BACKEND") == "local":
        st.warning("Running on the sample rows in the repository, not on Databricks.")
    try:
        latest, frames = get_frames()
    except Exception as error:
        LOG.exception("metric views not readable")
        access_help(skills, error)
        st.stop()
    weeks = closed_weeks(frames["adherence"], latest)
    if not weeks:
        st.error("No closed week is loaded yet, so nothing is flagged.")
        st.stop()
    rules = skills.rules
    names = carrier_names()
    if not names:
        st.caption("Carrier names are not available, so IDs are shown. Install `databricks/reference/05_cad_carrier_name.sql` and give the app access.")

    def name(carrier):
        return names.get(carrier, carrier)

    week, filters = filter_sidebar(frames, weeks, name)
    values, approved = rule_sidebar(rules)
    if not approved:
        st.caption("⚠ Trial loss rule. The process owner has not approved the values.")
    cases = rank(review(frames["adherence"], frames["cost"], values, week, rules["look_back_weeks"]), rules["focus"]["rank_by"])
    for case in cases:
        case.carrier_name = names.get(case.carrier, "")
    site_of = dict(zip(frames["adherence"]["lane"], frames["adherence"]["site"]))
    rows = filter_cases(case_rows(cases, frames, skills), filters, site_of)
    focus = focus_lanes([r["case"] for r in rows], rules["focus"]["lanes_per_week"])
    st.session_state.setdefault("view", VIEWS[0])
    view = st.segmented_control("View", VIEWS, key="view", label_visibility="collapsed") or VIEWS[0]
    if view == "Explorer":
        page_explorer(skills, frames, rows, filters, week, weeks, name)
    elif view == "Action list":
        page_actions(skills, rows, frames, week, values, approved, focus)
    elif view == "Skills":
        page_skills(skills)
    else:
        page_data(skills, frames, latest, week)


main()
