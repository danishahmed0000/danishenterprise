"""Turns checked findings into one HTML page. Adds no findings and escapes all text."""
from html import escape

STYLE = ("body{font:16px/1.5 system-ui,sans-serif;max-width:800px;margin:32px auto;padding:0 16px;color:#1d2733}"
         "table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #d5dbe1;padding:6px 8px;text-align:left;"
         "vertical-align:top}td.n,th.n{text-align:right}h1{font-size:26px}h2{font-size:19px;margin-top:28px}"
         ".note{background:#fff4d6;padding:10px 12px}")


def _list(items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>" if items else "<p>None.</p>"


def _said(item):
    text = f"{escape(item['text'])} [{escape(', '.join(item['evidence']))}]"
    who = item.get("confirmed_by")
    return text + (f" To be confirmed by {escape(str(who))}." if who else "")


def html(case, evidence, findings, wording, step, basis):
    rows = "".join(
        f"<tr><td>{t['week']}</td><td class=n>{t['lane_loads']}</td><td class=n>{t['expected']}</td>"
        f"<td class=n>{t['contract']}</td><td class=n>{t['spot']}</td><td class=n>{t['gap']}</td>"
        f"<td>{escape(t['result'])}</td></tr>" for t in case.trace)
    checks = "".join(f"<tr><td>{e['id']}</td><td>{escape(e['asks'])}</td><td>{escape(e['status'])}</td>"
                     f"<td>{escape(e['text'])}</td></tr>" for e in evidence)
    trial = "" if basis["approved"] else "<p class=note>Trial rule values. The process owner has not approved them.</p>"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{escape(case.case_id)}</title><style>{STYLE}</style></head><body>
<h1>{escape(case.case_id)}: lane {escape(case.lane)}, carrier {escape(case.carrier_label)}</h1>
<p>Status: {escape(case.status)}. Week of {basis['week']}.</p>{trial}
<h2>Summary</h2>{_list([_said(i) for i in findings['summary']])}
<h2>Numbers by week</h2><table><tr><th>Week of<th class=n>Lane loads<th class=n>Expected<th class=n>Contract<th class=n>Spot<th class=n>Gap<th>Result</tr>{rows}</table>
<h2>Checks</h2><table><tr><th>No.<th>Question<th>Result<th>Evidence</tr>{checks}</table>
<h2>Possible causes</h2>{_list([_said(i) for i in findings['possible_causes']])}
<h2>What we do not know</h2>{_list([escape(q) for q in findings['open_questions']])}
<h2>Next step</h2><p>{escape(step)} Nothing was sent.</p>
<h2>Basis</h2><p>Source: {escape(basis['source'])}. Rule: {escape(basis['rule'])}. Skills: {escape(basis['skills'])}. {escape(wording)}.</p>
</body></html>
"""
