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
from .report import LOW_NOTE, format_followup
from .visual import FONT_STACK, legend_html, path_svg

REFORM_LINE = ("These groups come from one quiz. Re-form them as skills improve: re-test after reteaching "
               "and move each student on when the skill is secure.")
PACKS_LINE = ("The six skill packs (fractions, decimals, percent, algebra, trigonometry, complex numbers) are author-written "
              "and not teacher-reviewed: unreviewed drafts until a teacher checks them.")
DRAFT_LINE = PACKS_LINE + " Results are likely gaps, not labels."


@dataclass
class PathDetail:
    """One evidence path of a group, with how many students showed it and the most common wrong answer on it."""
    text: str                     # "T04 > A05 > F03"
    path: list                    # ["T04", "A05", "F03"], the last one is the root
    students: int                 # students in the group whose evidence has this path
    question_id: str              # the most common wrong answer on this path ...
    label: str
    answer_text: str
    misconception: str            # ... and the misconception it reveals ("" when none is known)


@dataclass
class PlanGroup:
    skill_id: str
    skill_name: str
    anchor: str
    students: list
    evidence_paths: list          # "F10 > F05", most common first
    misconceptions: list          # misconception descriptions seen in this group, most common first
    starting_questions: list      # [{"id","text"}] pack questions on the skill
    path_details: list = field(default_factory=list)   # PathDetail, in the same order as evidence_paths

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
    names: dict = field(default_factory=dict)       # skill id -> name, for every skill in the store
    very_low: list = field(default_factory=list)    # students with below 40% right: check by hand first


def class_names(db):
    return [r["name"] for r in rdb.run(db, "MATCH (c:Class) RETURN c.name AS name ORDER BY name")]


def build_plan(db, class_name, session="default"):
    if class_name not in class_names(db):
        known = ", ".join(class_names(db)) or "none (load answers with a class_name column)"
        raise ValueError(f"No class {class_name!r} in this store. Classes: {known}")
    dg = Diagnoser(db, session)
    codes = [r["code"] for r in rdb.run(
        db, "MATCH (st:Student)-[:IN_CLASS]->(:Class {name:$c}) RETURN st.code AS code ORDER BY code", {"c": class_name})]
    plan = Plan(class_name, names=dict(dg.names))
    found = {}                                        # root -> {code: finding}
    for code in codes:
        d = dg.diagnose(code)
        if d.very_low:
            plan.very_low.append(code)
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
        answers, path_miscs, path_ids = {}, {}, {}
        for f in by_code.values():
            paths.update({" > ".join(e.path) for e in f.evidence})
            miscs.update({e.misconception for e in f.evidence if e.misconception})
            for e in f.evidence:
                key = " > ".join(e.path)
                path_ids[key] = e.path
                answers.setdefault(key, Counter())[(e.question_id, e.chosen_label, e.chosen_text)] += 1
                path_miscs.setdefault(key, Counter())[e.misconception or ""] += 1
        ordered = [p for p, _ in sorted(paths.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0]))]
        details = []
        for key in ordered:
            (qid, label, text), _ = sorted(answers[key].items(), key=lambda kv: (-kv[1], kv[0]))[0]
            misc, _ = sorted(path_miscs[key].items(), key=lambda kv: (-kv[1], kv[0] == "", kv[0]))[0]
            details.append(PathDetail(key, list(path_ids[key]), paths[key], qid, label, text, misc))
        starting = [{"id": qid, "text": text} for qid, text in dg.questions[root][:3]]
        plan.groups.append(PlanGroup(root, dg.names[root], dg.anchor(root), sorted(by_code), ordered,
                                     [m for m, _ in sorted(miscs.items(), key=lambda kv: (-kv[1], kv[0]))][:3],
                                     starting, details))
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


PRINT_CSS = ("""
body{font-size:15px;line-height:1.45;font-family:FONTSTACK;color:#1f2933;margin:1.5rem auto;max-width:56rem;padding:0 1rem}
h1{font-size:1.5rem;margin:0 0 .25rem}h2{font-size:1.15rem;margin:1.5rem 0 .4rem}
.group{border:1px solid #d9e2ec;border-left:6px solid #0b6e4f;border-radius:8px;padding:.6rem .9rem;margin:.7rem 0;break-inside:avoid}
.group h2{margin-top:.2rem}tr{break-inside:avoid}thead{display:table-header-group}.cp{display:inline-block;border:1px solid #d9e2ec;border-radius:999px;padding:0 .55rem;font-size:.85rem;color:#52606d}
.codes{font-weight:700;letter-spacing:.02em}.muted{color:#52606d}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #d9e2ec;padding:.3rem .4rem;text-align:left;vertical-align:top}
.note{background:#fff4d6;border:1px solid #f0d28a;border-radius:8px;padding:.5rem .75rem;margin:1rem 0}
.card.lowscore{background:#fff4d6;border:1px solid #f0d28a;border-left:6px solid #b7791f;border-radius:8px;padding:.5rem .75rem;margin:1rem 0}
@media print{body{margin:0;max-width:none;font-size:12px}.noprint{display:none}a{color:inherit;text-decoration:none}}
""").replace("FONTSTACK", FONT_STACK)


def _chips(codes, link):
    return "".join(f'<li class="chip">{link(c)}</li>' for c in codes)


def group_card_html(n, g, names, link, how=""):
    """One reteach group: title, students, the path diagram (top 3 paths), the text list, questions, how Relate found it."""
    anchor = f'<span class="cp">{esc(g.anchor)}</span>' if g.anchor else '<span class="cp">no curriculum anchor</span>'
    top, more = g.path_details[:3], len(g.path_details) - 3
    qs = "".join(f"<li><strong>{esc(q['id'])}</strong>: {esc(q['text'])}</li>" for q in g.starting_questions)
    miscs = "".join(f"<li>{esc(m)}</li>" for m in g.misconceptions)
    text_list = "".join(f"<li><code>{esc(d.text)}</code> <span class=\"muted\">- {d.students} student"
                        f"{'s' if d.students != 1 else ''}</span></li>" for d in g.path_details)
    summary = (f"+{more} more path{'s' if more != 1 else ''} (all {len(g.path_details)} as text)" if more > 0
               else "All evidence paths as text")
    shown = f"the {len(top)} strongest of {len(g.path_details)}" if more > 0 else f"all {len(top)}"
    return (f'<section class="group" id="g-{esc(g.skill_id)}"><div class="ghead"><p class="kicker">Group {n} '
            f'&middot; {len(g.students)} student{"s" if len(g.students) != 1 else ""}</p>'
            f"<h2>Reteach {esc(g.title)} {anchor}</h2></div>"
            f'<ul class="chips" aria-label="Students">{_chips(g.students, link)}</ul>'
            f'<h3>Why this skill: evidence paths <span class="muted">({shown}, most students first)</span></h3>'
            f'<div class="diagram">{path_svg(g.skill_id, top, names, g.skill_id)}</div>'
            f'<details class="pathlist"><summary>{summary}</summary><p class="muted">Evidence path (wrong answers on '
            f'&rarr; root): {esc("; ".join(g.evidence_paths))}</p><ul>{text_list}</ul></details>'
            + (f"<h3>Misconceptions seen</h3><ul>{miscs}</ul>" if miscs else "")
            + f"<h3>Start with these pack questions</h3><ul>{qs}</ul>{how}</section>")


def split_groups(groups):
    """Groups with 2+ students (worth a reteach lesson), then one-student groups (individual follow-up)."""
    return [g for g in groups if len(g.students) > 1], [g for g in groups if len(g.students) == 1]


def individual_open(single):
    n = len({c for g in single for c in g.students})
    return (f'<details class="individual"><summary>Individual follow-up ({n} student{"s" if n != 1 else ""})</summary>'
            '<p class="muted">Each of these skills is the likely gap for one student only.</p>')


def low_note_html(codes, link):
    return (f'<div class="card lowscore" role="note"><strong>{esc(LOW_NOTE)}:</strong> '
            f'{", ".join(link(c) for c in codes)}. <span class="muted">Under 40% right: guessing or a bad day explains '
            "this as well as a skill gap.</span></div>")


def plan_body_html(p, links=False, names=None, how=""):
    def code(c):
        return f'<a href="/student/{esc(c)}">{esc(c)}</a>' if links else esc(c)

    names = {**p.names, **(names or {})}
    out = [f"<h1>Reteach plan - Class {esc(p.class_name)}</h1>",
           '<p class="lead">Groups are named by the skill to reteach. Each diagram reads left to right: a wrong answer, '
           "the misconception it suggests, the skill it was on, then down through earlier skills to the root to reteach first.</p>",
           legend_html()]
    if p.very_low:
        out.append(low_note_html(p.very_low, code))
    if not p.groups:
        out.append("<p>No reteach groups: no likely gap was found yet.</p>")
    shared, single = split_groups(p.groups)
    for n, g in enumerate(shared, start=1):
        out.append(group_card_html(n, g, names, code, how))
    if single:
        out.append(individual_open(single)
                   + "".join(group_card_html(n, g, names, code, how) for n, g in enumerate(single, start=len(shared) + 1))
                   + "</details>")
    if p.not_sure:
        items = "".join(
            f'<li class="ns"><div class="ns-who">{code(n.student)} <span class="muted">possible starting point: '
            f"{esc(n.root_name)} ({esc(n.root)})</span></div>"
            f'<div class="ask"><span class="ask-label">Ask next</span> {esc(_ask(n))}</div></li>' for n in p.not_sure)
        out.append('<section class="notsure" id="not-sure"><h2>Not sure yet</h2><p>Ask one question first. '
                   f"Do not reteach yet.</p><ul>{items}</ul></section>")
    out.append(f'<details class="nogap" id="no-gap"><summary>No gap found ({len(p.no_gap)} student'
               f'{"s" if len(p.no_gap) != 1 else ""})</summary><ul class="chips">{_chips(p.no_gap, code) or "<li>-</li>"}'
               "</ul></details>")
    if p.no_answers:
        out.append("<h2>Not enough answers</h2><p>" + ", ".join(code(c) for c in p.no_answers) + "</p>")
    out.append(f'<p class="note">{esc(REFORM_LINE)}<br>{esc(DRAFT_LINE)}</p>')
    return "".join(out)


def plan_html(p):
    """A standalone page to print or save: no scripts, no outside files, student codes only."""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Reteach plan - Class {esc(p.class_name)}'
            f"</title><style>{PRINT_CSS}</style></head><body>"
            + plan_body_html(p).replace('<details class="individual">', '<details class="individual" open>')   # on paper
            + "</body></html>")
