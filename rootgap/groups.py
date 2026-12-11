"""Class view: group students by likely root and end each group with an action for the teacher."""
from dataclasses import dataclass, field

from . import db as rdb
from .diagnose import LIKELY, Diagnoser


@dataclass
class Group:
    skill_id: str
    skill_name: str
    students: list
    reasons: dict            # student code -> one-line reason
    action: str


@dataclass
class NotSure:
    student: str
    root: str
    root_name: str
    why: str
    followup: object         # diagnose.Followup or None
    check_by_hand: bool


@dataclass
class StudentRow:
    student: str
    score: int
    answered: int
    outcome: str
    likely_roots: list


@dataclass
class ClassView:
    groups: list = field(default_factory=list)
    not_sure: list = field(default_factory=list)
    no_gap: list = field(default_factory=list)
    no_answers: list = field(default_factory=list)
    students: list = field(default_factory=list)
    very_low: list = field(default_factory=list)    # below 40% right: check by hand before reteaching


def _reason(finding):
    own = [e for e in finding.evidence if e.path == [finding.root]]
    n = len(own)
    seen = next((e.misconception for e in own if e.misconception), None)
    text = f"{n} wrong answer{'s' if n != 1 else ''} on this skill"
    if seen:
        text += f", for example: {seen}"
    if finding.prereqs:
        text += "; earlier skills look fine"
    return text


def _why_not_sure(finding):
    bits = []
    if finding.root_status != "gap":
        bits.append("only a few wrong answers so far")
    unchecked = [p["name"] for p in finding.prereqs if p["status"] != "ok"]
    if unchecked:
        bits.append("not checked yet: " + ", ".join(unchecked))
    return "; ".join(bits) or "not enough evidence"


def action_text(skill_name, skill_id, students):
    n = len(students)
    who = "this student" if n == 1 else f"these {n} students"
    return f"Reteach {skill_name} ({skill_id}) to {who}: {', '.join(students)}"


def class_codes(db, class_name):
    return {r["code"] for r in rdb.run(
        db, "MATCH (st:Student)-[:IN_CLASS]->(:Class {name:$c}) RETURN st.code AS code", {"c": class_name})}


def class_view(db, session="default", class_name=None):
    """All students with answers, or only the students of one class."""
    dg = Diagnoser(db, session)
    view = ClassView()
    by_root = {}
    keep = class_codes(db, class_name) if class_name else None
    for code in dg.students():
        if keep is not None and code not in keep:
            continue
        d = dg.diagnose(code)
        view.students.append(StudentRow(code, d.score, d.answered, d.outcome, d.likely_roots))
        if d.very_low:
            view.very_low.append(code)
        if d.outcome == "no_gap":
            view.no_gap.append(code)
        for f in d.findings:
            if f.result == LIKELY:
                by_root.setdefault(f.root, {})[code] = f
            else:
                view.not_sure.append(NotSure(code, f.root, f.root_name, _why_not_sure(f), f.followup, f.check_by_hand))

    for root, found in by_root.items():
        students = sorted(found)
        name = dg.names[root]
        view.groups.append(Group(root, name, students, {c: _reason(f) for c, f in found.items()},
                                 action_text(name, root, students)))
    view.groups.sort(key=lambda g: (-len(g.students), g.skill_id))

    view.no_answers = [r["code"] for r in rdb.run(
        db, "MATCH (st:Student) WHERE NOT EXISTS { MATCH (st)-[c:CHOSE]->() WHERE c.session = $session } "
            "RETURN st.code AS code ORDER BY code", {"session": session}) if keep is None or r["code"] in keep]
    return view
