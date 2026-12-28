"""Prepares approved actions and enforces policy.yaml. This app never sends anything."""
import json
import re
from datetime import datetime, timezone

FIELD = re.compile(r"\{\{(\w+)\}\}")
SAFE_FIELDS = {"lane", "weeks", "offered", "accepted", "contact_name", "sender_name"}


def next_step(case, facts, reports):
    """Which skill fits, or an internal check. Returns (skill or None, reason)."""
    if case.status == "recovered":
        return "close-loss", "The gap is back within the limit."
    if case.status == "watch":
        return None, "Not a loss yet. Look again next week."
    if facts["rejected"] or facts["expired"]:
        return "contact-carrier", "The carrier rejected an offer or let one expire."
    if any(e["check"] == "rate-setup" and e["status"] == "found" for e in reports):
        return None, "Ask the transport system key user to check the rate. The carrier rejected nothing."
    return None, "Ask the transport planner. The carrier rejected nothing, so do not write to it."


def draft_first_message(skills, case, facts):
    """Fill the approved template. Only listed fields can reach a carrier."""
    template = skills.text("contact-carrier/messages/first-message.en.md")
    unknown = set(FIELD.findall(template)) - SAFE_FIELDS
    if unknown:
        raise ValueError(f"template uses fields that may not be shared: {', '.join(sorted(unknown))}")
    values = {"lane": case.lane, "offered": f"{facts['offered']} load" + ("" if facts["offered"] == 1 else "s"), "accepted": facts["accepted"],
              "weeks": ", ".join(f"{w.isocalendar().week:02d}/{w.isocalendar().year}" for w in case.weeks)}
    return FIELD.sub(lambda m: str(values.get(m.group(1), f"[{m.group(1).replace('_', ' ')}]")), template)


def blockers(skills, skill, case, facts, user, approvers, ledger, decided):
    """Why a decision cannot be recorded now. Empty means it can."""
    policy, reasons = skills.policy(skill), []
    if policy["autonomy"] != "ask":
        reasons.append(f"The app supports only the level 'ask', not '{policy['autonomy']}'.")
    if not ledger:
        reasons.append("The decision record is switched off (CAD_LEDGER_TABLE is empty).")
    if not approvers:
        reasons.append("No approver is set (CAD_APPROVERS is empty).")
    elif not user or user.lower() not in approvers:
        reasons.append("You are not on the approver list.")
    if skill == "contact-carrier" and not (facts["rejected"] or facts["expired"]):
        reasons.append("The carrier rejected nothing.")
    if skill == "close-loss" and case.status != "recovered":
        reasons.append("The loss has not recovered.")
    if (case.case_id, skill) in decided:
        reasons.append("A decision for this case and step is already recorded.")
    return reasons


class Ledger:
    """Adds decisions to the Unity Catalog table. Never changes a row."""

    COLUMNS = ["case_id", "use_case", "skill", "skill_version", "autonomy", "evidence", "draft",
               "edited_by_approver", "decision", "decided_by", "decided_at", "result"]

    def __init__(self, backend, table):
        if not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*){2}", table):
            raise ValueError("CAD_LEDGER_TABLE must be catalog.schema.table")
        self.backend, self.table = backend, ".".join(f"`{p}`" for p in table.split("."))

    def decided(self):
        rows = self.backend.query(f"SELECT DISTINCT case_id, skill FROM {self.table}")
        return {(r.case_id, r.skill) for r in rows.itertuples(index=False)}

    def add(self, skills, skill, case, evidence, draft, decision, user):
        if decision not in ("approved", "rejected"):
            raise ValueError("unknown decision")
        if (case.case_id, skill) in self.decided():
            raise ValueError("a decision for this case and step is already recorded")
        record = {
            "case_id": case.case_id, "use_case": skills.use_case["name"], "skill": skill,
            "skill_version": skills.version(skill), "autonomy": skills.policy(skill)["autonomy"],
            "evidence": json.dumps({e["id"]: e["text"] for e in evidence}), "draft": draft,
            "edited_by_approver": False, "decision": decision, "decided_by": user,
            "decided_at": datetime.now(timezone.utc).replace(tzinfo=None),
            "result": "recorded only, nothing was sent",
        }
        marks = ", ".join("?" for _ in self.COLUMNS)
        self.backend.execute(f"INSERT INTO {self.table} ({', '.join(self.COLUMNS)}) VALUES ({marks})",
                             [record[c] for c in self.COLUMNS])
        return record
