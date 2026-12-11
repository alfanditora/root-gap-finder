"""Plain-text wording of results, used by the command line."""
import re

from .diagnose import LIKELY, WEAKER

STATUS_WORDS = {"ok": "looks fine", "gap": "gap", "unsure": "unsure", "untested": "not checked yet"}


def format_followup(f):
    return f'{f.question_id} (skill {f.skill_id}): "{f.question_text}"  [{f.reason}]'


LOW_NOTE = "Very low overall score: check by hand before reteaching"
EVIDENCE_SHOWN = 10                 # evidence rows shown per likely gap before "show all"


def anchor_path(path, anchors):
    """The curriculum anchors along a skill path, e.g. "CCSS Math 5.NF.1 > CCSS Math 6.NS.4"."""
    if not anchors or not any(anchors.get(s) for s in path):
        return ""
    out = []
    for s in path:
        a = anchors.get(s) or "no anchor"
        if not out or out[-1] != a:              # two skills on the same standard: show the code once
            out.append(a)
    return " > ".join(out)


def group_evidence(evidence, anchors=None):
    """One entry per wrong answer; an answer that counts against two skills lists both skill paths."""
    merged = {}
    for e in evidence:
        entry = merged.setdefault((e.question_id, e.chosen_label), {"e": e, "paths": [], "curriculum": []})
        path = " > ".join(e.path)
        if path not in entry["paths"]:
            entry["paths"].append(path)
            entry["curriculum"].append(anchor_path(e.path, anchors))
    return list(merged.values())


def source_note(e):
    """Short note on the research behind a misconception: it shows the misconception exists, not our option mapping."""
    if not e.source_ref:
        return ""
    short = re.sub(r"\s*https?://\S+", "", e.source_ref).strip(" ,;")
    return f"{e.source_status} source: {short}"


def format_evidence(e, paths=None, curriculum=None):
    mis = e.misconception or "no known misconception for this choice"
    if source_note(e):
        mis += f" [{source_note(e)}]"
    paths = paths or [" > ".join(e.path)]
    text = (f'{e.question_id} "{e.question_text}" - chose {e.chosen_label} "{e.chosen_text}" '
            f"-> {mis} -> skill path to the root: {' | '.join(paths)}")
    curriculum = [c for c in (curriculum or []) if c]
    if curriculum:
        text += f" (curriculum: {' | '.join(curriculum)})"
    return text


def root_title(f):
    anchor = f.anchors.get(f.root, "") if f.anchors else ""
    return f"{f.root_name} ({f.root})" + (f", {anchor}" if anchor else "")


def format_diagnosis(d):
    if d.outcome == "no_answers":
        return f"Not enough answers for {d.student}. Load this student's answers first."
    lines = [f"Student {d.student}: {d.score} of {d.answered} answers right"]
    if d.outcome == "no_gap":
        lines.append("No gap found. Every skill with answers looks fine.")
        return "\n".join(lines)
    for f in d.findings:
        lines.append("")
        if f.result == LIKELY:
            lines.append(f"Likely gap: {root_title(f)}")
            if f.prereqs:
                lines.append("  Earlier skills look fine: " + "; ".join(f"{p['name']} ({p['id']})" for p in f.prereqs))
            else:
                lines.append("  This skill has no earlier skill in the map.")
        elif f.result == WEAKER:
            lines.append(f"Weaker possible root: {root_title(f)}")
            lines.append(f"  Less evidence ({f.score} wrong options) than the likely gap above; check it after reteaching.")
        else:
            lines.append(f"Not sure yet. Possible starting point: {root_title(f)}")
            for p in f.prereqs:
                if p["status"] != "ok":
                    lines.append(f"  Earlier skill {p['name']} ({p['id']}): {STATUS_WORDS[p['status']]}")
            if f.root_status != "gap":
                lines.append("  Too few wrong answers on this skill to call it a gap.")
            if f.followup:
                lines.append("  Ask next: " + format_followup(f.followup))
            else:
                lines.append("  No question left in the pack for this. Please check by hand.")
        lines.append("  Evidence (wrong answer -> misconception -> skill path to the root):")
        lines += ["    " + format_evidence(g["e"], g["paths"], g["curriculum"]) for g in group_evidence(f.evidence, f.anchors)]
    return "\n".join(lines)


def format_next(d):
    if d.outcome == "no_answers":
        return f"Not enough answers for {d.student}."
    asks = [f for f in d.findings if f.result not in (LIKELY, WEAKER)]
    if not asks:
        return "No follow-up needed."
    lines = []
    for f in asks:
        if f.followup:
            lines.append(f"For {f.root_name} ({f.root}), ask: " + format_followup(f.followup))
        else:
            lines.append(f"For {f.root_name} ({f.root}): no question left in the pack. Please check by hand.")
    return "\n".join(lines)


def format_view(view):
    lines = []
    if view.groups:
        lines.append("Reteach groups (likely gaps)")
        for g in view.groups:
            lines.append(f"  {g.action}")
            for code in g.students:
                lines.append(f"    {code}: {g.reasons[code]}")
    else:
        lines.append("No reteach groups yet.")
    if view.not_sure:
        lines.append("")
        lines.append("Not sure yet (do not reteach yet; ask the follow-up first)")
        for n in view.not_sure:
            ask = format_followup(n.followup) if n.followup else "no question left in the pack, check by hand"
            lines.append(f"  {n.student}: possible start {n.root_name} ({n.root}) - {n.why}. Ask: {ask}")
    if view.no_gap:
        lines.append("")
        lines.append("No gap found: " + ", ".join(view.no_gap))
    if view.no_answers:
        lines.append("")
        lines.append("Not enough answers: " + ", ".join(view.no_answers))
    return "\n".join(lines)


def format_search(text, result):
    lines = [f'Question: "{text}"']
    if result.words:
        lines.append("Words used for the search: " + " ".join(result.words))
    if result.suggestions:
        lines.append("Suggested skills (a guide only; you decide):")
        for n, s in enumerate(result.suggestions, start=1):
            lines.append(f"  {n}. {s.skill_id} {s.name}")
        lines.append("Is this the skill? Run again with --pick N to confirm one.")
    else:
        lines.append("No suggestion. Here is the full skill list:")
        lines += [f"  {s['id']} {s['name']}" for s in result.all_skills]
    return "\n".join(lines)


def format_context(ctx):
    lines = [f"Confirmed: {ctx.name} ({ctx.skill_id})"]
    if ctx.earlier:
        lines.append("Earlier skills to check (closest first):")
        lines += [f"  {p['id']} {p['name']}" for p in ctx.earlier]
    else:
        lines.append("This skill has no earlier skill in the map.")
    lines.append("Quiz questions in the pack for this skill:")
    lines += [f'  {q["id"]}: {q["text"]}' for q in ctx.questions]
    return "\n".join(lines)
