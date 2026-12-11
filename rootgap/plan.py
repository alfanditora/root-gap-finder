"""Reteach plan for one class: groups by shared likely root, a "not sure yet" list, a "no gap found" list.

Groups are named by the skill to reteach, never by how able a student is. Export as text, a printable HTML page or CSV
(student codes only).
"""
import csv
import html
import io
from collections import Counter
from dataclasses import dataclass, field

from . import db as rdb
from .diagnose import LIKELY, WEAKER, Diagnoser
from .report import format_followup

REFORM_LINE = ("These groups come from one quiz. Re-form them as skills improve: re-test after reteaching "
               "and move each student on when the skill is secure.")
DRAFT_LINE = "The fraction skill pack is an unreviewed draft until a teacher checks it. Results are likely gaps, not labels."


@dataclass
class PlanGroup:
    skill_id: str
    skill_name: str
    anchor: str
    students: list
    evidence_paths: list          # "F10 > F05", most common first
    misconceptions: list          # misconception descriptions seen in this group, most common first
    starting_questions: list      # [{"id","text"}] pack questions on the skill

    @property
    def title(self):
        return f"{self.skill_name} ({self.skill_id})"


@dataclass
class PlanNotSure:
    student: str
    root: str
    root_name: str
    anchor: str
    followup: object              # diagnose.Followup or None
    check_by_hand: bool


@dataclass
class Plan:
    class_name: str
    groups: list = field(default_factory=list)
    not_sure: list = field(default_factory=list)
    no_gap: list = field(default_factory=list)
    no_answers: list = field(default_factory=list)


def class_names(db):
    return [r["name"] for r in rdb.run(db, "MATCH (c:Class) RETURN c.name AS name ORDER BY name")]


def build_plan(db, class_name, session="default"):
    if class_name not in class_names(db):
        known = ", ".join(class_names(db)) or "none (load answers with a class_name column)"
        raise ValueError(f"No class {class_name!r} in this store. Classes: {known}")
    dg = Diagnoser(db, session)
    codes = [r["code"] for r in rdb.run(
        db, "MATCH (st:Student)-[:IN_CLASS]->(:Class {name:$c}) RETURN st.code AS code ORDER BY code", {"c": class_name})]
    plan = Plan(class_name)
    found = {}                                        # root -> {code: finding}
    for code in codes:
        d = dg.diagnose(code)
        if d.outcome == "no_answers":
            plan.no_answers.append(code)
            continue
        if d.outcome == "no_gap":
            plan.no_gap.append(code)
            continue
        for f in d.findings:
            if f.result == LIKELY:
                found.setdefault(f.root, {})[code] = f
        unsure = [f for f in d.findings if f.result not in (LIKELY, WEAKER)]
        if unsure:
            f = next((x for x in unsure if x.followup), unsure[0])      # one follow-up question per student
            plan.not_sure.append(PlanNotSure(code, f.root, f.root_name, dg.anchor(f.root), f.followup, f.check_by_hand))

    for root, by_code in found.items():
        paths, miscs = Counter(), Counter()
        for f in by_code.values():
            paths.update({" > ".join(e.path) for e in f.evidence})
            miscs.update({e.misconception for e in f.evidence if e.misconception})
        starting = [{"id": qid, "text": text} for qid, text in dg.questions[root][:3]]
        plan.groups.append(PlanGroup(root, dg.names[root], dg.anchor(root), sorted(by_code),
                                     [p for p, _ in sorted(paths.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))],
                                     [m for m, _ in sorted(miscs.items(), key=lambda kv: (-kv[1], kv[0]))][:3],
                                     starting))
    plan.groups.sort(key=lambda g: (-len(g.students), g.skill_id))
    return plan


# ------------------------------------------------------------------ text

def _ask(n):
    return format_followup(n.followup) if n.followup else "no question left in the pack: check by hand"


def format_plan(p):
    lines = [f"Reteach plan - Class {p.class_name}",
             "Groups are named by the skill to reteach. Start with the pack questions listed.", ""]
    if not p.groups:
        lines.append("No reteach groups: no likely gap was found yet.")
    for n, g in enumerate(p.groups, start=1):
        lines.append(f"Group {n}: {g.title}" + (f" - {g.anchor}" if g.anchor else " - no curriculum anchor"))
        lines.append(f"  Students ({len(g.students)}): {', '.join(g.students)}")
        lines.append(f"  Evidence path (wrong answers on -> root): {'; '.join(g.evidence_paths)}")
        if g.misconceptions:
            lines.append(f"  Misconceptions seen: {'; '.join(g.misconceptions)}")
        lines.append("  Start with these pack questions:")
        lines += [f"    {q['id']}: {q['text']}" for q in g.starting_questions]
        lines.append("")
    if p.not_sure:
        lines.append("Not sure yet - ask one question first, do not reteach yet")
        lines += [f"  {n.student}: possible starting point {n.root_name} ({n.root}). Ask: {_ask(n)}" for n in p.not_sure]
        lines.append("")
    lines.append("No gap found: " + (", ".join(p.no_gap) or "-"))
    if p.no_answers:
        lines.append("Not enough answers: " + ", ".join(p.no_answers))
    lines += ["", REFORM_LINE, DRAFT_LINE]
    return "\n".join(lines)


# ------------------------------------------------------------------ CSV (codes only)

CSV_COLUMNS = ["class_name", "list", "skill_id", "skill_name", "curriculum", "student_code", "ask_next"]


def plan_csv(p):
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=CSV_COLUMNS, lineterminator="\n")
    w.writeheader()
    for g in p.groups:
        for c in g.students:
            w.writerow({"class_name": p.class_name, "list": "reteach group", "skill_id": g.skill_id,
                        "skill_name": g.skill_name, "curriculum": g.anchor, "student_code": c, "ask_next": ""})
    for n in p.not_sure:
        w.writerow({"class_name": p.class_name, "list": "not sure yet", "skill_id": n.root, "skill_name": n.root_name,
                    "curriculum": n.anchor, "student_code": n.student, "ask_next": _ask(n)})
    for label, codes in (("no gap found", p.no_gap), ("not enough answers", p.no_answers)):
        for c in codes:
            w.writerow({"class_name": p.class_name, "list": label, "skill_id": "", "skill_name": "", "curriculum": "",
                        "student_code": c, "ask_next": ""})
    return out.getvalue()


# ------------------------------------------------------------------ HTML

def esc(v):
    return html.escape(str(v), quote=True)


PRINT_CSS = """
body{font:15px/1.45 system-ui,Segoe UI,Arial,sans-serif;color:#1f2933;margin:1.5rem auto;max-width:56rem;padding:0 1rem}
h1{font-size:1.5rem;margin:0 0 .25rem}h2{font-size:1.15rem;margin:1.5rem 0 .4rem}
.group{border:1px solid #d9e2ec;border-left:6px solid #0b6e4f;border-radius:8px;padding:.6rem .9rem;margin:.7rem 0;break-inside:avoid}
.group h2{margin-top:.2rem}tr{break-inside:avoid}thead{display:table-header-group}.cp{display:inline-block;border:1px solid #d9e2ec;border-radius:999px;padding:0 .55rem;font-size:.85rem;color:#52606d}
.codes{font-weight:700;letter-spacing:.02em}.muted{color:#52606d}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #d9e2ec;padding:.3rem .4rem;text-align:left;vertical-align:top}
.note{background:#fff4d6;border:1px solid #f0d28a;border-radius:8px;padding:.5rem .75rem;margin:1rem 0}
@media print{body{margin:0;max-width:none;font-size:12px}.noprint{display:none}a{color:inherit;text-decoration:none}}
"""


def plan_body_html(p, links=False):
    def code(c):
        return f'<a href="/student/{esc(c)}">{esc(c)}</a>' if links else esc(c)

    out = [f"<h1>Reteach plan - Class {esc(p.class_name)}</h1>",
           '<p class="muted">Groups are named by the skill to reteach. Start with the pack questions listed.</p>']
    if not p.groups:
        out.append("<p>No reteach groups: no likely gap was found yet.</p>")
    for n, g in enumerate(p.groups, start=1):
        anchor = f' <span class="cp">{esc(g.anchor)}</span>' if g.anchor else ' <span class="cp">no curriculum anchor</span>'
        qs = "".join(f"<li><strong>{esc(q['id'])}</strong>: {esc(q['text'])}</li>" for q in g.starting_questions)
        miscs = (f"<p><strong>Misconceptions seen:</strong> {esc('; '.join(g.misconceptions))}</p>" if g.misconceptions else "")
        out.append(f'<section class="group"><h2>Group {n}: {esc(g.title)}{anchor}</h2>'
                   f'<p><strong>Students ({len(g.students)}):</strong> <span class="codes">'
                   f'{", ".join(code(c) for c in g.students)}</span></p>'
                   f"<p><strong>Evidence path</strong> (wrong answers on &rarr; root): {esc('; '.join(g.evidence_paths))}</p>"
                   f"{miscs}<p><strong>Start with these pack questions:</strong></p><ul>{qs}</ul></section>")
    if p.not_sure:
        rows = "".join(f"<tr><td>{code(n.student)}</td><td>{esc(n.root_name)} ({esc(n.root)})</td><td>{esc(_ask(n))}</td></tr>"
                       for n in p.not_sure)
        out.append("<h2>Not sure yet</h2><p class=\"muted\">Ask one question first. Do not reteach yet.</p>"
                   "<table><thead><tr><th>Student</th><th>Possible starting point</th><th>Ask next</th></tr></thead>"
                   f"<tbody>{rows}</tbody></table>")
    out.append("<h2>No gap found</h2><p>" + (", ".join(code(c) for c in p.no_gap) or "-") + "</p>")
    if p.no_answers:
        out.append("<h2>Not enough answers</h2><p>" + ", ".join(code(c) for c in p.no_answers) + "</p>")
    out.append(f'<p class="note">{esc(REFORM_LINE)}<br>{esc(DRAFT_LINE)}</p>')
    return "".join(out)


def plan_html(p):
    """A standalone page to print or save: no scripts, no outside files, student codes only."""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Reteach plan - Class {esc(p.class_name)}'
            f"</title><style>{PRINT_CSS}</style></head><body>{plan_body_html(p)}</body></html>")
