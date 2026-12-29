"""Tests the CAD SQL, rules, checks and app on the sample rows in this repository."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "apps/cad")]
import build_app
from cad import actions, checks, explain, explore, report, rules
from cad.data import MetricViews
from cad.skills import Skills
from local_warehouse import LocalWarehouse

W1 = date(2026, 1, 5)


@pytest.fixture(scope="module")
def warehouse():
    return LocalWarehouse()


@pytest.fixture(scope="module")
def skills():
    return Skills()


@pytest.fixture(scope="module")
def frames(warehouse, skills):
    return MetricViews(warehouse, skills.binding).load_all()


# --- SQL against the source tables ---

def test_every_load_is_counted_once(warehouse, frames):
    total = warehouse.db.execute("SELECT COUNT(*) FROM transportation_load").fetchone()[0]
    assert total == 300
    assert frames["adherence"]["all_loads"].sum() == total
    assert frames["cost"]["loads"].sum() == total


def test_cost_matches_the_invoices(warehouse, frames):
    total, spot = warehouse.db.execute(
        "SELECT SUM(i.extra_cost_eur), SUM(i.extra_cost_eur) FILTER (WHERE l.is_spot) "
        "FROM freight_cost_freight_invoice i JOIN transportation_load l USING (load_id)").fetchone()
    assert frames["cost"]["extra_cost_eur"].sum() == pytest.approx(total)
    assert frames["cost"]["spot_extra_cost_eur"].sum() == pytest.approx(spot)
    assert 0 < spot < total


def test_expected_loads_equal_the_lane_loads(frames):
    a = frames["adherence"]
    lanes = a[a["has_allocation"]].groupby(["lane", "week"])[["expected_loads", "all_loads"]].sum()
    assert (lanes["expected_loads"] - lanes["all_loads"]).abs().max() < 1e-6


def test_one_lane_by_hand(frames):
    row = frames["adherence"].query("lane == 'EUS-2000101-05' and carrier == '15300233'")
    row = row[row["week"] == date(2026, 1, 12)].iloc[0]
    assert (row["expected_loads"], row["contract_loads"]) == (pytest.approx(2.8), 1)
    assert row["gap_loads"] == pytest.approx(1.8)


def test_binding_names_exist_in_the_metric_views(warehouse, skills):
    for source in skills.binding["sources"].values():
        if source["view"] in ("transportation_load_metric_view", "cad_carrier_name"):
            continue
        model = warehouse.metrics[source["view"]]
        assert set(source["measures"].values()) <= {m["name"] for m in model["measures"]}
        assert set(source["dimensions"].values()) <= {d["name"] for d in model["dimensions"]}


def test_case_loads_match_the_lane_count(warehouse, skills, frames):
    week = date(2026, 1, 12)
    loads = MetricViews(warehouse, skills.binding).case_loads("EUS-2000101-05", [week])
    a = frames["adherence"]
    assert len(loads) == a[(a["lane"] == "EUS-2000101-05") & (a["week"] == week)]["all_loads"].sum() == 4


def test_values_are_sent_as_parameters(skills):
    text, parameters = MetricViews(None, skills.binding).sql("cost", ["load"], ["loads"], {"lane": ("=", "x' OR 1=1")})
    assert "OR 1=1" not in text and parameters == ["x' OR 1=1"]


# --- the loss rule ---

VALUES = {"gap_percent_at_least": 20, "gap_loads_at_least": 0.5, "weeks_in_a_row": 2, "minimum_lane_loads": 2,
          "recovered_gap_percent_below": 10, "recovered_weeks_in_a_row": 1}
NO_COST = pd.DataFrame(columns=["lane", "week", "spot_extra_cost_eur"])


def history(taken, lane_loads=10):
    """Carrier A should take half of the lane; it takes the numbers given."""
    rows = []
    for i, count in enumerate(taken):
        week = W1 + timedelta(weeks=i)
        for carrier, contract, expected in (("A", count, lane_loads / 2), ("B", lane_loads - count, 0)):
            rows.append({"week": week, "lane": "L", "carrier": carrier, "has_allocation": True, "expected_loads": expected,
                         "contract_loads": contract, "spot_loads": 0, "gap_loads": max(expected - contract, 0), "all_loads": contract})
    return pd.DataFrame(rows)


def status(taken, week_index, **changes):
    found = rules.review(history(taken, changes.pop("lane_loads", 10)), NO_COST, {**VALUES, **changes}, W1 + timedelta(weeks=week_index))
    return found[0] if found else None


def test_loss_moves_from_watch_to_new_to_open_to_recovered():
    taken = [5, 2, 2, 2, 5, 5]
    assert [getattr(status(taken, i), "status", None) for i in range(6)] == [None, "watch", "new", "open", "recovered", None]


def test_case_id_stays_the_same_until_recovery_then_changes():
    taken = [2, 2, 2, 5, 2, 2]
    ids = [status(taken, i).case_id for i in (1, 2, 3)]
    assert len(set(ids)) == 1
    assert status(taken, 5).case_id != ids[0]


def test_case_id_survives_a_long_loss():
    taken = [2] * 14
    assert len({status(taken, i).case_id for i in range(1, 14)}) == 1
    assert status(taken, 13).weeks_open == 14


def test_a_lane_that_stopped_moving_is_dropped():
    found = rules.review(history([2, 2]), NO_COST, VALUES, W1 + timedelta(weeks=12))
    assert found == []


def test_small_lanes_are_not_judged():
    assert status([0, 0, 0], 2, lane_loads=1) is None


def test_an_open_week_is_never_offered():
    frame = history([5, 5])
    assert rules.closed_weeks(frame, W1 + timedelta(days=12)) == [W1]
    assert len(rules.closed_weeks(frame, W1 + timedelta(days=13))) == 2


def test_trial_values_are_used_until_all_are_approved(skills):
    r = json.loads(json.dumps(skills.rules))
    assert rules.rule_values(r)[1] is False
    r["approved_values"] = {k: 1 for k in r["approved_values"]}
    assert rules.rule_values(r)[1] is True


def test_focus_counts_a_lane_once():
    cases = [rules.Case(str(i), lane, str(i), "new", W1) for i, lane in enumerate(["X", "X", "Y", "Z"])]
    assert rules.focus_lanes(cases, 2) == ["X", "Y"]


# --- checks, wording and report ---

@pytest.fixture(scope="module")
def reviewed(frames, skills):
    values, _ = rules.rule_values(skills.rules)
    cases = rules.review(frames["adherence"], frames["cost"], values, date(2026, 1, 12))
    return [(c, *checks.investigate(c, frames, skills.checks, skills.reasons)) for c in cases]


def test_sample_gives_cases_and_every_finding_is_supported(reviewed):
    assert len(reviewed) > 10
    for case, evidence, _ in reviewed:
        assert [e["id"] for e in evidence] == ["E1", "E2", "E3", "E4", "E5", "E6"]
        assert explain.problems(explain.by_rule(case, evidence), evidence) == []


def good(evidence):
    return {"summary": [{"text": evidence[0]["text"], "evidence": ["E1"]}], "possible_causes": [], "open_questions": []}


@pytest.mark.parametrize("change", [
    lambda a: a["summary"][0].update(text="The gap was 98765 loads."),
    lambda a: a["summary"][0].update(evidence=["E99"]),
    lambda a: a["summary"][0].update(evidence=[]),
    lambda a: a["summary"][0].update(text="The carrier is the confirmed reason."),
    lambda a: a["open_questions"].append("Why were 98765 loads late?"),
    lambda a: a.pop("open_questions"),
    lambda a: a.update(summary="text"),
    lambda a: a.update(summary=[]),
])
def test_unsupported_model_answers_are_refused(reviewed, skills, change):
    case, evidence, _ = reviewed[0]
    answer = good(evidence)
    assert explain.explain(skills, case, evidence, "m", lambda *_: json.dumps(answer))[1].startswith("Worded by m")
    change(answer)
    findings, wording = explain.explain(skills, case, evidence, "m", lambda *_: json.dumps(answer))
    assert wording.startswith("Fixed wording") and findings == explain.by_rule(case, evidence)


def test_a_failing_model_does_not_stop_the_review(reviewed, skills):
    def fail(*_):
        raise TimeoutError
    case, evidence, _ = reviewed[0]
    assert explain.explain(skills, case, evidence, "m", fail)[0] == explain.by_rule(case, evidence)


def test_the_model_reads_the_skills(reviewed, skills):
    case, evidence, _ = reviewed[0]
    assert skills.body("loss-patterns") in explain.prompt(skills, case, evidence)[0]["content"]


def test_report_escapes_text(reviewed):
    case, evidence, _ = reviewed[0]
    findings = {"summary": [{"text": "<script>x</script>", "evidence": ["E1"]}], "possible_causes": [], "open_questions": []}
    page = report.html(case, evidence, findings, "w", "s", {"week": W1, "approved": False, "source": "a", "rule": "b", "skills": "c"})
    assert "<script>" not in page and "&lt;script&gt;" in page and "Trial rule values" in page


# --- slicing ---

SLICE_WEEKS = [date(2026, 1, 12), date(2026, 1, 5), date(2025, 12, 29)]


def test_every_slice_adds_up_to_the_same_total(frames):
    week = SLICE_WEEKS[0]
    table = explore.facts_table(frames, [week])
    whole = explore.totals(table)
    a, c = frames["adherence"], frames["cost"]
    assert whole["gap"] == pytest.approx(a[(a["week"] == week) & a["has_allocation"]]["gap_loads"].sum())
    assert whole["spot_eur"] == pytest.approx(c[c["week"] == week]["spot_extra_cost_eur"].sum())
    for column in ("site", "carrier"):
        parts = [explore.totals(explore.facts_table(frames, [week], **{column + "s": [v]})) for v in table[column].unique()]
        for key in ("expected", "gap", "spot_eur"):
            assert sum(p[key] for p in parts) == pytest.approx(whole[key]), (column, key)


@pytest.mark.parametrize("measure", ["gap", "spot_eur", "gap_pct"])
def test_heat_map_totals_match_the_headline(frames, measure):
    table = explore.facts_table(frames, SLICE_WEEKS)
    grid = explore.pivot(table, "site", "week", measure, sort_by=SLICE_WEEKS[0])
    for week in SLICE_WEEKS:
        assert grid.at[explore.ALL, week] == pytest.approx(explore.totals(table[table["week"] == week])[measure])
    assert grid.at[explore.ALL, explore.ALL] == pytest.approx(explore.totals(table)[measure])


def test_case_filters(reviewed, frames, skills):
    rows = [{"case": c, "step": explore.step_key(c, actions.next_step(c, f, e)[0], e), "has_spot": c.lane_spot_extra_cost_eur > 0}
            for c, e, f in reviewed]
    site_of = dict(zip(frames["adherence"]["lane"], frames["adherence"]["site"]))
    keep = lambda **k: explore.filter_cases(rows, explore.Filters(**k), site_of)
    assert keep() == rows
    assert {site_of[r["case"].lane] for r in keep(sites=["MAR"])} == {"MAR"}
    assert {r["step"] for r in keep(steps=["contact-carrier"])} == {"contact-carrier"}
    assert 0 < len(keep(spot_only=True)) < len(rows)
    assert keep(sites=["none"]) == []


def test_facts_of_a_slice_are_usable_as_evidence(frames):
    table = explore.facts_table(frames, SLICE_WEEKS)
    facts = explore.stands_out(table, SLICE_WEEKS[0], SLICE_WEEKS[1], [], explore.Filters())
    assert [f["id"] for f in facts] == [f"E{i + 1}" for i in range(len(facts))]
    assert "36.4 of 105" in facts[0]["text"]
    answer = {"summary": [{"text": f["text"], "evidence": [f["id"]]} for f in facts], "recommendations": [], "open_questions": []}
    assert explain.problems(answer, facts, explain.SLICE_PARTS) == []
    answer["recommendations"] = [{"text": "Move 999 loads", "evidence": ["E1"]}]
    assert explain.problems(answer, facts, explain.SLICE_PARTS)


def test_an_empty_slice_says_so(frames):
    table = explore.facts_table(frames, SLICE_WEEKS, sites=["none"])
    assert explore.pivot(table, "site", "week", "gap").empty
    assert explore.stands_out(table, SLICE_WEEKS[0], None, [], explore.Filters(sites=["none"]))[0]["kind"] == "none"


# --- actions ---

def test_no_message_when_the_carrier_rejected_nothing(reviewed):
    seen = set()
    for case, evidence, facts in reviewed:
        skill, _ = actions.next_step(case, facts, evidence)
        if case.status in ("new", "open"):
            seen.add(skill)
            assert (skill == "contact-carrier") == bool(facts["rejected"] or facts["expired"])
    assert seen == {"contact-carrier", None}


def test_draft_holds_no_cost_and_no_other_carrier(reviewed, skills):
    drafts = 0
    for case, evidence, facts in reviewed:
        if actions.next_step(case, facts, evidence)[0] == "contact-carrier":
            text = actions.draft_first_message(skills, case, facts)
            drafts += 1
            assert "EUR" not in text and "spot" not in text.lower() and "{{" not in text
            assert case.lane in text and f"we offered you {facts['offered']} load" in text
            assert f"accepted {facts['accepted']}." in " ".join(text.split())
    assert drafts


class FakeBackend:
    def __init__(self):
        self.rows = []

    def query(self, sql, parameters=()):
        return pd.DataFrame([(r[0], r[2]) for r in self.rows], columns=["case_id", "skill"])

    def execute(self, sql, parameters=()):
        assert sql.count("?") == len(parameters)
        self.rows.append(parameters)


def test_only_a_listed_approver_can_decide_and_only_once(reviewed, skills):
    case, evidence, facts = next(x for x in reviewed if actions.next_step(x[0], x[2], x[1])[0] == "contact-carrier")
    ledger = actions.Ledger(FakeBackend(), "a.b.c")
    ask = lambda user, who, led: actions.blockers(skills, "contact-carrier", case, facts, user, who, led, led.decided() if led else set())
    assert ask("a@x", {"a@x"}, None) and ask("a@x", set(), ledger) and ask("b@x", {"a@x"}, ledger) and ask("", {"a@x"}, ledger)
    assert ask("a@x", {"a@x"}, ledger) == []
    record = ledger.add(skills, "contact-carrier", case, evidence, "draft", "approved", "a@x")
    assert record["result"] == "recorded only, nothing was sent"
    assert ask("a@x", {"a@x"}, ledger)
    with pytest.raises(ValueError):
        ledger.add(skills, "contact-carrier", case, evidence, "draft", "approved", "a@x")


def test_ledger_table_matches_the_insert(warehouse):
    sql = (ROOT / "databricks/ledger/21_cad_decision_ledger.sql").read_text()
    import re
    assert re.findall(r"^  (\w+) (?:STRING|BOOLEAN|TIMESTAMP)", sql, re.M) == actions.Ledger.COLUMNS


def test_app_skills_are_current():
    assert build_app.main(["--check"]) == 0


# --- the app itself, page by page, on the sample rows ---

def open_app(monkeypatch, **env):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("CAD_BACKEND", "local")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    app = AppTest.from_file(str(ROOT / "apps/cad/app.py"), default_timeout=90).run()
    assert not app.exception
    return app


def metric(app, label):
    return next(m.value for m in app.metric if m.label == label)


def test_explorer_opens_with_the_sample_totals(monkeypatch):
    app = open_app(monkeypatch)
    assert app.title[0].value == "CAD explorer"
    assert (metric(app, "Expected loads"), metric(app, "Missed loads"), metric(app, "Gap")) == ("105", "36.4", "35%")
    assert metric(app, "Spot cost above contract") == "1,009 EUR"
    assert next(b for b in app.button if b.label == "Ask AI for a deeper summary").disabled


def test_filters_change_the_numbers_and_clear(monkeypatch):
    app = open_app(monkeypatch)
    app.multiselect(key="f_sites").set_value(["MAR"]).run()
    assert not app.exception and metric(app, "Missed loads") == "7.6"
    app.multiselect(key="f_statuses").set_value(["recovered"]).run()
    app.toggle(key="f_spot").set_value(True).run()
    assert not app.exception
    next(b for b in app.button if b.label == "Clear filters").click().run()
    assert not app.exception and metric(app, "Missed loads") == "36.4"


def test_every_view_and_slice_runs(monkeypatch):
    app = open_app(monkeypatch)
    for measure in explore.MEASURES:
        for row in ("Site", "Carrier", "Lane"):
            app.selectbox(key="x_measure").set_value(measure)
            app.selectbox(key="x_rows").set_value(row).run()
            assert not app.exception, (measure, row)
    for view in ("Action list", "Skills", "Data check"):
        app.session_state["view"] = view
        app.run()
        assert not app.exception, view


def test_action_list_opens_every_case_and_decisions_stay_off(monkeypatch):
    app = open_app(monkeypatch)
    app.session_state["view"] = "Action list"
    app.run()
    cases = app.radio(key="case_id").options
    ids = list_ids()
    assert len(cases) == len(ids) == 30
    for index in (0, 5, 12, 29):
        app.radio(key="case_id").set_value(ids[index]).run()
        assert not app.exception
        assert all(b.disabled for b in app.button if b.label in ("Approve", "Reject"))


def list_ids():
    from cad.rules import rank, review, rule_values
    s = Skills()
    f = MetricViews(LocalWarehouse(), s.binding).load_all()
    values, _ = rule_values(s.rules)
    return [c.case_id for c in rank(review(f["adherence"], f["cost"], values, date(2026, 1, 12)), s.rules["focus"]["rank_by"]) if c.status != "watch"]


def test_the_model_runs_only_on_the_button(monkeypatch):
    calls = []

    def fake(model, messages):
        calls.append(model)
        fact = json.loads(messages[1]["content"])["evidence"][0]
        return json.dumps({"summary": [{"text": fact["text"], "evidence": [fact["id"]]}], "recommendations": [], "open_questions": []})

    monkeypatch.setattr(explain, "ask_databricks", fake)
    monkeypatch.setattr(explain.explain_slice, "__defaults__", (fake,))
    app = open_app(monkeypatch, CAD_MODEL="test-model")
    app.multiselect(key="f_sites").set_value(["EUS"]).run()
    assert calls == []
    app.button(key="ask-ai").click().run()
    assert not app.exception and calls == ["test-model"]
    assert any("Written by test-model" in c.value for c in app.caption)
    app.multiselect(key="f_sites").set_value(["AMI"]).run()
    assert calls == ["test-model"]
    assert any("The view changed" in c.value for c in app.caption)


def test_app_flags_nothing_when_data_cannot_be_read(monkeypatch):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    st.cache_resource.clear()
    st.cache_data.clear()
    monkeypatch.delenv("CAD_BACKEND", raising=False)
    monkeypatch.delenv("DATABRICKS_WAREHOUSE_ID", raising=False)
    monkeypatch.setenv("DATABRICKS_HOST", "https://example.invalid")
    monkeypatch.setenv("DATABRICKS_TOKEN", "x")
    app = AppTest.from_file(str(ROOT / "apps/cad/app.py"), default_timeout=90).run()
    assert not app.exception and "nothing is flagged" in app.error[0].value
    assert not app.tabs


def test_app_names_the_blocked_view_and_prints_the_grants(monkeypatch):
    import local_warehouse
    import streamlit as st
    st.cache_resource.clear()
    st.cache_data.clear()
    normal = LocalWarehouse.query

    def blocked(self, sql, parameters=()):
        if "cad_tender_metrics" in sql:
            raise PermissionError("[INSUFFICIENT_PERMISSIONS] Insufficient privileges:\nUser does not have SELECT on cad_tender_metrics")
        return normal(self, sql.replace(" LIMIT 1", ""), parameters)

    monkeypatch.setattr(local_warehouse.LocalWarehouse, "query", blocked)
    monkeypatch.setenv("DATABRICKS_CLIENT_ID", "11111111-2222-3333-4444-555555555555")
    app = open_app(monkeypatch)
    assert "SELECT on cad_tender_metrics" in app.code[0].value
    results = app.table[0].value["Result"]
    assert "SELECT" in results["cad_tender_metrics"]
    assert (results.drop("cad_tender_metrics") == "Can be read").all() and len(results) == 5
    grants = app.code[1].value
    assert grants.count("`11111111-2222-3333-4444-555555555555`;") == 7
    assert "GRANT USE SCHEMA ON SCHEMA `danishenterprise`.`danishenterprise`" in grants
    st.cache_resource.clear()
    st.cache_data.clear()


# --- carrier names ---

def test_name_table_covers_every_carrier_and_runs_twice(warehouse):
    import duckdb
    db = duckdb.connect()
    text = (ROOT / "databricks/reference/05_cad_carrier_name.sql").read_text(encoding="utf-8")
    import sqlglot
    for _ in range(2):
        for statement in sqlglot.transpile(text.replace("danishenterprise.danishenterprise.", ""), read="databricks", write="duckdb"):
            db.execute(statement)
    rows = dict(db.execute("SELECT carrier_id, carrier_name FROM cad_carrier_name").fetchall())
    assert db.execute("SELECT COUNT(*) FROM cad_carrier_name").fetchone()[0] == len(rows) == 14
    assert rows == dict(warehouse.db.execute("SELECT carrier_id, carrier_name FROM cad_carrier_name").fetchall())
    used = {r[0] for r in warehouse.db.execute(
        "SELECT carrier_id FROM transportation_load UNION SELECT carrier_id FROM freight_cost_lane_allocation").fetchall()}
    assert used <= set(rows)


def test_carriers_with_one_name_also_show_their_id(skills):
    class Two:
        def query(self, sql, parameters=()):
            return pd.DataFrame({"id": ["1", "2", "3", "4"], "name": ["Same", "Same", "Other", " "]})
    assert MetricViews(Two(), skills.binding).carrier_names() == {"1": "Same (1)", "2": "Same (2)", "3": "Other"}


def page_text(app):
    return " ".join([m.value for m in app.markdown] + [s.value for s in app.subheader])


def test_app_shows_names_and_filters_by_them(monkeypatch):
    app = open_app(monkeypatch)
    choices = app.multiselect(key="f_carriers").options
    assert "Bergental Spedition" in choices and not any(c.isdigit() for c in choices) and choices == sorted(choices)
    app.multiselect(key="f_carriers").set_value(["15300233"]).run()
    assert not app.exception and metric(app, "Missed loads") == "11.8"
    assert "for carrier Bergental Spedition" in page_text(app)
    app.selectbox(key="x_rows").set_value("Carrier").run()
    assert list(app.dataframe[0].value.index) == ["Bergental Spedition", "All"]
    cases = app.dataframe[1].value
    assert set(cases["Carrier"]) == {"Bergental Spedition"} and set(cases["Carrier ID"]) == {"15300233"}
    app.session_state["view"] = "Action list"
    app.run()
    assert "Bergental Spedition (15300233)" in page_text(app)


def test_app_falls_back_to_ids_without_names(monkeypatch):
    import streamlit as st
    st.cache_data.clear()

    def fail(self):
        raise PermissionError("no access")
    monkeypatch.setattr(MetricViews, "carrier_names", fail)
    app = open_app(monkeypatch)
    assert "15300233" in app.multiselect(key="f_carriers").options
    assert any("Carrier names are not available" in c.value for c in app.caption)
    assert metric(app, "Missed loads") == "36.4"
    st.cache_data.clear()
