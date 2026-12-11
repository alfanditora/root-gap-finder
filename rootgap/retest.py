"""Retest loop: after reteaching, enter new answers in another session and compare with the first quiz.

Each session is judged on its own answers. For every likely root from the first quiz:
  cleared        the retest has answers on that skill and it now looks fine
  remaining      the retest still shows wrong answers on it ("gap" or "unsure")
  not retested   the retest has no answer on that skill (never called cleared)
New roots are roots in the retest that were not roots before, with the usual "likely" / "not sure yet" rule.
"""
from dataclasses import dataclass, field

from . import db as rdb
from .diagnose import LIKELY, Diagnoser
from .report import format_followup


@dataclass
class Change:
    student: str
    before: list                                         # likely roots in the first quiz
    cleared: list = field(default_factory=list)
    remaining: list = field(default_factory=list)        # (skill, status in the retest: gap | unsure)
    new: list = field(default_factory=list)              # (skill, likely | not_sure)
    not_retested: list = field(default_factory=list)
    new_followups: list = field(default_factory=list)    # follow-up questions for new "not sure yet" roots
    absent: bool = False                                 # no answers at all in the retest


def sessions(db):
    return [r["s"] for r in rdb.run(db, "MATCH ()-[c:CHOSE]->() RETURN DISTINCT c.session AS s ORDER BY s")]


def compare(db, before="default", after="retest", class_name=None):
    known = sessions(db)
    if before == after:
        raise ValueError("Pick two different sessions to compare.")
    for s in (before, after):
        if s not in known:
            raise ValueError(f"No answers in session {s!r}. Sessions: {', '.join(known) or 'none'}")
    if class_name is not None and not rdb.run(db, "MATCH (c:Class {name:$c}) RETURN c", {"c": class_name}):
        raise ValueError(f"No class {class_name!r} in this store.")
    b, a = Diagnoser(db, before), Diagnoser(db, after)
    codes = b.students()
    if class_name is not None:
        inside = {r["code"] for r in rdb.run(db, "MATCH (st:Student)-[:IN_CLASS]->(:Class {name:$c}) "
                                                 "RETURN st.code AS code", {"c": class_name})}
        codes = [c for c in codes if c in inside]
    out = []
    for code in codes:
        db_, da = b.diagnose(code), a.diagnose(code)
        ch = Change(code, db_.likely_roots)
        if da.outcome == "no_answers":
            ch.absent, ch.not_retested = True, list(ch.before)
            out.append(ch)
            continue
        for r in ch.before:
            status = da.statuses[r].status
            if status == "ok":
                ch.cleared.append(r)
            elif status == "untested":
                ch.not_retested.append(r)
            else:
                ch.remaining.append((r, status))
        for f in da.findings:
            if f.root in ch.before:
                continue
            ch.new.append((f.root, "likely" if f.result == LIKELY else "not_sure"))
            if f.result != LIKELY and f.followup:
                ch.new_followups.append(f.followup)
        out.append(ch)
    return out


def _names(db):
    return {r["id"]: r["n"] for r in rdb.run(db, "MATCH (s:Skill) RETURN s.id AS id, s.name_en AS n")}


WORDS = {"gap": "still a gap", "unsure": "still some wrong answers", "likely": "likely gap", "not_sure": "not sure yet"}


def format_retest(changes, before, after, names=None):
    names = names or {}

    def skill(s):
        return f"{names[s]} ({s})" if s in names else s

    total = {k: sum(len(getattr(c, k)) for c in changes) for k in ("cleared", "remaining", "new", "not_retested")}
    lines = [f"Retest: '{after}' compared with '{before}'. Each session is judged on its own answers.",
             f"Cleared {total['cleared']}, Remaining {total['remaining']}, New {total['new']}, "
             f"Not retested {total['not_retested']}", ""]
    for c in changes:
        parts = []
        if c.cleared:
            parts.append("Cleared: " + "; ".join(skill(s) for s in c.cleared))
        if c.remaining:
            parts.append("Remaining: " + "; ".join(f"{skill(s)} - {WORDS[st]}" for s, st in c.remaining))
        if c.new:
            parts.append("New: " + "; ".join(f"{skill(s)} - {WORDS[st]}" for s, st in c.new))
        if c.not_retested:
            why = "no answers in the retest" if c.absent else "no retest answer on this skill"
            parts.append("Not retested: " + "; ".join(skill(s) for s in c.not_retested) + f" ({why})")
        if parts:
            lines.append(f"{c.student}: " + ". ".join(parts) + ".")
            lines += [f"    Ask next: {format_followup(f)}" for f in c.new_followups]
    if len(lines) == 3:
        lines.append("Nothing to compare: no likely root before and nothing new.")
    return "\n".join(lines)
