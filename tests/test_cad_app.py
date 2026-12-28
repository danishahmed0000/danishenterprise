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
from cad import actions, checks, explain, report, rules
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
        if source["view"] == "transportation_load_metric_view":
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

def test_app_runs(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv("CAD_BACKEND", "local")
    app = AppTest.from_file(str(ROOT / "apps/cad/app.py"), default_timeout=90).run()
    assert not app.exception
    assert app.title[0].value == "CAD weekly review"
    assert all(b.disabled for b in app.button)
    case = next(s for s in app.selectbox if s.label == "Case")
    for option in case.options[:6]:
        next(s for s in app.selectbox if s.label == "Case").select(option).run()
        assert not app.exception
    next(s for s in app.selectbox if s.label == "Closed week").select_index(2).run()
    assert not app.exception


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
