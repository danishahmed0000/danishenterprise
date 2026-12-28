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
from cad.explain import explain
from cad.report import html
from cad.rules import closed_weeks, focus_lanes, rank, review, rule_values
from cad.skills import Skills

logging.basicConfig(level=logging.INFO)
LOG = logging.getLogger("cad")
STATUS = {"new": "New", "open": "Still open", "recovered": "Recovered", "watch": "Watch"}
RESULT = {"found": "⚠ Found", "clear": "✓ Clear", "no data": "— No data"}

st.set_page_config(page_title="CAD weekly review", page_icon="🚚", layout="wide")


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
    with st.sidebar:
        st.header("Loss rule")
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


def page_list(cases, focus):
    def table(rows):
        st.dataframe(pd.DataFrame([{
            "Case": c.case_id, "Lane": c.lane, "Carrier": c.carrier, "Weeks": c.weeks_open,
            "Expected loads": round(c.expected_loads, 1), "Contract loads": int(c.contract_loads),
            "Gap (loads)": round(c.gap_loads, 1), "Gap (%)": round(c.gap_pct),
            "Lane spot extra cost (EUR)": round(c.lane_spot_extra_cost_eur),
        } for c in rows]), hide_index=True, width="stretch")

    for status, help_text in (("new", "Met the rule for the first time this week."),
                              ("open", "Met the rule in an earlier week and has not recovered."),
                              ("recovered", "Back within the limit this week.")):
        rows = [c for c in cases if c.status == status]
        st.subheader(f"{STATUS[status]} ({len(rows)})")
        st.caption(help_text)
        if rows:
            table(rows)
    watch = [c for c in cases if c.status == "watch"]
    with st.expander(f"Watch ({len(watch)}): a gap this week, but not for enough weeks yet"):
        if watch:
            table(watch)
    if focus:
        st.info("Start with: " + ", ".join(focus))
    st.caption("Lane spot extra cost belongs to the lane. Do not add it up when a lane has two cases.")


def page_case(skills, cases, frames, week, values, approved):
    options = [c for c in cases if c.status != "watch"] or cases
    if not options:
        st.info("No cases this week.")
        return
    case = st.selectbox("Case", options, format_func=lambda c: f"{STATUS[c.status]} · {c.lane} · carrier {c.carrier}")
    evidence, facts = investigate(case, frames, skills.checks, skills.reasons)
    findings, wording = get_findings(case.case_id, week, tuple(values.items()), os.getenv("CAD_MODEL", "").strip(),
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
            loads = get_case_loads(case.lane, tuple(case.weeks))
            loads.insert(1, "this carrier", loads["carrier"] == case.carrier)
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


def main():
    skills = get_skills()
    st.title("CAD weekly review")
    if os.getenv("CAD_BACKEND") == "local":
        st.warning("Running on the sample rows in the repository, not on Databricks.")
    try:
        latest, frames = get_frames()
    except Exception as error:
        LOG.exception("metric views not readable")
        st.error("The metric views could not be read, so nothing is flagged.")
        st.code(str(error).splitlines()[0][:300])
        st.write("Check that the CAD views are installed, the app has `SELECT` on them, and a SQL warehouse is attached.")
        st.stop()
    weeks = closed_weeks(frames["adherence"], latest)
    if not weeks:
        st.error("No closed week is loaded yet, so nothing is flagged.")
        st.stop()
    rules = skills.rules
    values, approved = rule_sidebar(rules)
    week = st.selectbox("Closed week", weeks, format_func=week_name)
    if not approved:
        st.warning("Trial rule values. The process owner has not approved them.")
    cases = rank(review(frames["adherence"], frames["cost"], values, week, rules["look_back_weeks"]), rules["focus"]["rank_by"])
    focus = focus_lanes(cases, rules["focus"]["lanes_per_week"])
    tabs = st.tabs(["This week", "One case", "Skills", "Data check"])
    with tabs[0]:
        page_list(cases, focus)
    with tabs[1]:
        page_case(skills, cases, frames, week, values, approved)
    with tabs[2]:
        page_skills(skills)
    with tabs[3]:
        page_data(skills, frames, latest, week)


main()
