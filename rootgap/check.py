"""Pack checker. check_pack looks at the files; check_db looks at the loaded graph."""
import re
from collections import Counter
from dataclasses import dataclass

from . import db as rdb


@dataclass
class Problem:
    kind: str      # dangling | duplicate | anchor | evidence | loop | no_question | correct_count | unanchored (warning)
    ids: list
    message: str


def check_pack(pack, external=frozenset(), external_misconceptions=frozenset()):
    """Problems that can only be seen in the files (the loader would silently drop dangling links).

    `external`: skill ids from earlier packs (cross-pack prerequisites and misconceptions may point to them).
    `external_misconceptions`: misconception ids from earlier packs (a wrong option may reveal one of them).
    """
    problems = []
    for name, rows, key in [("skill", pack.skills, lambda r: r["id"]),
                            ("question", pack.questions, lambda r: r["id"]),
                            ("option", pack.options, lambda r: r["id"]),
                            ("misconception", pack.misconceptions, lambda r: r["id"]),
                            ("option label", pack.options, lambda r: (r["question_id"], r["label"]))]:
        for k, n in Counter(key(r) for r in rows).items():
            if n > 1:
                label = k if isinstance(k, str) else "/".join(k)
                problems.append(Problem("duplicate", [label if isinstance(k, str) else k[0]],
                                        f"{name} {label} appears {n} times"))
    own_skills = {s["id"] for s in pack.skills}
    skills = own_skills | set(external)
    questions = {q["id"] for q in pack.questions}
    miscs = {m["id"] for m in pack.misconceptions} | set(external_misconceptions)

    def dangle(ref, kind, where):
        extra = (f" (not in this pack, nor in {', '.join(pack.depends_on)})"
                 if kind in ("skill", "misconception") and pack.depends_on else "")
        problems.append(Problem("dangling", [ref], f"{where} points to unknown {kind} {ref}{extra}"))

    for r in pack.requires:
        for ref in (r["skill_id"], r["requires_id"]):
            if ref not in skills:
                dangle(ref, "skill", f"requires.csv ({r['skill_id']} -> {r['requires_id']})")
    for m in pack.misconceptions:
        if m["hinders_skill_id"] not in skills:
            dangle(m["hinders_skill_id"], "skill", f"misconception {m['id']}")
    for q in pack.questions:
        if q["skill_id"] not in own_skills:
            dangle(q["skill_id"], "skill", f"question {q['id']}")
    for o in pack.options:
        if o["question_id"] not in questions:
            dangle(o["question_id"], "question", f"option {o['id']}")
        if o["misconception_id"] and o["misconception_id"] not in miscs:
            dangle(o["misconception_id"], "misconception", f"option {o['id']}")
    problems += _anchor_problems(pack) + _evidence_problems(pack)
    return problems


STATUSES = {"verified", "unverified"}
HAS_URL = re.compile(r"https?://\S+")


def _evidence_problems(pack):
    """A reference needs a status; "verified" means we opened it, so it must say where (a URL)."""
    problems = []
    for m in pack.misconceptions:
        ref, status = m.get("evidence_ref", ""), (m.get("evidence_status") or "").lower()
        msg = None
        if status and status not in STATUSES:
            msg = f"evidence_status {status!r} must be verified or unverified"
        elif ref and not status:
            msg = "evidence_ref is given but evidence_status is empty (verified or unverified)"
        elif status == "verified" and not HAS_URL.search(ref):
            msg = "is marked verified but evidence_ref has no URL"
        elif status and not ref:
            msg = "has an evidence_status but no evidence_ref"
        if msg:
            problems.append(Problem("evidence", [m["id"]], f"misconception {m['id']} {msg}"))
    return problems


ANCHOR_FIELDS = ("anchor_framework", "anchor_code", "anchor_text", "anchor_status")
CCSS = "CCSS Math"
# CCSS codes as printed in the official standards PDF: grade.domain.number[part], or HS conceptual category-domain.
CCSS_CODE = re.compile(r"^(?:(?:K|[1-8])\.[A-Z]{1,3}|[NAFGS]-[A-Z]{2,3})\.\d{1,2}[a-e]?$")


def _anchor_problems(pack):
    """An anchor is all four columns or none; the status says whether we checked it; CCSS codes must look right."""
    problems = []
    for s in pack.skills:
        fw, code, text, status = (s.get(c, "") for c in ANCHOR_FIELDS)
        if not (fw or code or text or status):
            continue
        if not (fw and code and text and status):
            problems.append(Problem("anchor", [s["id"]], f"skill {s['id']}: {', '.join(ANCHOR_FIELDS)} must be "
                                                         "filled in together (or all left empty)"))
        elif status not in ("verified", "unverified"):
            problems.append(Problem("anchor", [s["id"]], f"skill {s['id']}: anchor_status must be verified or unverified"))
        elif fw == CCSS and not CCSS_CODE.match(code):
            problems.append(Problem("anchor", [s["id"]], f"skill {s['id']}: {code!r} is not a CCSS code like 5.NF.1 "
                                                         "or A-REI.3"))
    return problems


def check_pack_folder(directory):
    """check_pack for a pack folder, with the skills of the packs named in its depends_on.txt."""
    import os

    from .pack import read_pack

    pack = read_pack(directory)
    external, external_miscs = set(), set()
    for name in pack.depends_on:
        other = os.path.join(os.path.dirname(os.path.abspath(directory)), name)
        if not os.path.isdir(other):
            return [Problem("dangling", [name], f"depends_on.txt names pack {name!r}, but there is no folder {other}")]
        earlier = read_pack(other)
        external |= {s["id"] for s in earlier.skills}
        external_miscs |= {m["id"] for m in earlier.misconceptions}
    return check_pack(pack, external=external, external_misconceptions=external_miscs)


def check_anchors(pack):
    """Warnings, not errors: skills with no curriculum anchor (a teacher should place them or leave them out)."""
    return [Problem("unanchored", [s["id"]], f"skill {s['id']} ({s['name_en']}) has no curriculum anchor")
            for s in pack.skills if not s.get("anchor_code")]


def check_db(db):
    """Problems in the loaded graph: loops, skills nobody asks about, questions without exactly one right answer."""
    problems = []
    loops = [r["id"] for r in rdb.run(
        db, "MATCH (s:Skill) WHERE EXISTS { MATCH (s)-[:REQUIRES*1..]->(s) } RETURN s.id AS id ORDER BY id")]
    if loops:
        problems.append(Problem("loop", loops, "Prerequisite loop through: " + ", ".join(loops)))
    for r in rdb.run(db, "MATCH (s:Skill) WHERE NOT EXISTS { MATCH (:Question)-[:TESTS]->(s) } "
                         "RETURN s.id AS id ORDER BY id"):
        problems.append(Problem("no_question", [r["id"]], f"Skill {r['id']} has no question"))
    for r in rdb.run(db, "MATCH (q:Question) OPTIONAL MATCH (q)-[:HAS_OPTION]->(o:Option {correct:true}) "
                         "WITH q, count(o) AS n WHERE n <> 1 RETURN q.id AS id, n ORDER BY id"):
        problems.append(Problem("correct_count", [r["id"]],
                                f"Question {r['id']} has {r['n']} correct options (needs exactly 1)"))
    return problems
