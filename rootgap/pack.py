"""Skill packs: read the CSV files, load them into Relate, export them again, load class answers."""
import csv
import os
import re
from dataclasses import dataclass, field

from . import db as rdb
from .text import stem_text

STUDENT_CODE = re.compile(r"^[A-Za-z0-9_-]{1,12}$")
CLASS_NAME = re.compile(r"^[A-Za-z0-9_-]{1,12}$")
TRUE = {"1", "true", "yes", "y", "t"}
ANCHOR_COLUMNS = ("anchor_framework", "anchor_code", "anchor_text", "anchor_status")
LEGACY_ANCHOR_COLUMNS = ("cp_phase", "cp_element", "cp_ref")    # old format: Indonesia CP 2025, migrated on read
LEGACY_FRAMEWORK = "Indonesia CP 2025"
EVIDENCE_COLUMNS = ("evidence_ref", "evidence_status")
URL = re.compile(r"https?://\S+")


class PackError(Exception):
    pass


class AnswerError(Exception):
    pass


@dataclass
class Pack:
    skills: list = field(default_factory=list)          # id,name_en,name_id,keywords[,anchor_* columns]
    requires: list = field(default_factory=list)        # skill_id,requires_id
    misconceptions: list = field(default_factory=list)  # id,hinders_skill_id,description[,evidence_ref,evidence_status]
    questions: list = field(default_factory=list)       # id,skill_id,text
    options: list = field(default_factory=list)         # id,question_id,label,text,is_correct,misconception_id
    depends_on: list = field(default_factory=list)      # names of earlier packs (sibling folders), from depends_on.txt


def _rows(path, columns):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            raise PackError(f"{os.path.basename(path)}: missing column(s) {', '.join(missing)}")
        return [{c: (row.get(c) or "").strip() for c in (reader.fieldnames or [])} for row in reader]


def _migrate_legacy_anchor(skill):
    """Old packs used cp_phase, cp_element, cp_ref (Indonesia CP 2025). Turn them into the framework-neutral columns."""
    phase, element, ref = (skill.pop(c, "") or "" for c in LEGACY_ANCHOR_COLUMNS)
    if ref and not skill["anchor_code"]:
        skill.update(anchor_framework=LEGACY_FRAMEWORK, anchor_code=f"Phase {phase}, {element}",
                     anchor_text=ref, anchor_status="verified")


def read_pack(directory):
    """Read a pack folder (skills, requires, misconceptions, questions, options CSV)."""
    def p(name):
        path = os.path.join(directory, name)
        if not os.path.exists(path):
            raise PackError(f"{directory}: missing file {name}")
        return path

    pack = Pack()
    pack.skills = _rows(p("skills.csv"), ["id", "name_en", "name_id", "keywords"])
    for s in pack.skills:                       # optional curriculum anchor columns
        for c in ANCHOR_COLUMNS:
            s.setdefault(c, "")
        _migrate_legacy_anchor(s)
        s["anchor_status"] = s["anchor_status"].lower()
    pack.requires = _rows(p("requires.csv"), ["skill_id", "requires_id"])
    pack.misconceptions = _rows(p("misconceptions.csv"), ["id", "hinders_skill_id", "description"])
    for m in pack.misconceptions:               # optional research evidence columns
        for c in EVIDENCE_COLUMNS:
            m.setdefault(c, "")
        m["evidence_status"] = m["evidence_status"].lower()
    pack.questions = _rows(p("questions.csv"), ["id", "skill_id", "text"])
    pack.options = _rows(p("options.csv"), ["id", "question_id", "label", "text", "is_correct", "misconception_id"])
    for o in pack.options:
        o["is_correct"] = str(o["is_correct"]).strip().lower() in TRUE
        o["label"] = o["label"].upper()
    deps = os.path.join(directory, "depends_on.txt")
    if os.path.exists(deps):
        with open(deps, encoding="utf-8-sig") as f:
            pack.depends_on = [line.strip() for line in f if line.strip() and not line.startswith("#")]
    return pack


PACK_ORDER = ("fractions", "decimals", "percent", "algebra", "trig", "complex")   # each pack only needs earlier ones


def read_all_packs(packs_dir, names=PACK_ORDER):
    """All shipped packs merged into one Pack (in load order), e.g. for a quiz that spans topics."""
    merged = Pack()
    for name in names:
        p = read_pack(os.path.join(packs_dir, name))
        for part in ("skills", "requires", "misconceptions", "questions", "options"):
            getattr(merged, part).extend(getattr(p, part))
    return merged


def load_all_packs(db, packs_dir, names=PACK_ORDER):
    """Load the shipped packs one by one, in an order where each pack's earlier packs are already there."""
    for name in names:
        load_pack(db, read_pack(os.path.join(packs_dir, name)))


PACK_NOTES = {"fractions": "draft, not teacher-reviewed", "decimals": "draft, not teacher-reviewed",
              "percent": "draft, not teacher-reviewed", "algebra": "author-written, not teacher-reviewed",
              "trig": "author-written, not teacher-reviewed", "complex": "author-written, not teacher-reviewed"}


def pack_table(packs_dir, names=PACK_ORDER):
    """Markdown table of the shipped packs, counted from the files (the README shows this, so it cannot drift)."""
    lines = ["| Pack | Skills | Questions | Misconceptions | Needs | Status |", "|---|---|---|---|---|---|"]
    total = [0, 0, 0]
    for name in names:
        p = read_pack(os.path.join(packs_dir, name))
        n = [len(p.skills), len(p.questions), len(p.misconceptions)]
        total = [a + b for a, b in zip(total, n)]
        lines.append(f"| `packs/{name}` | {n[0]} | {n[1]} | {n[2]} | {', '.join(p.depends_on) or '-'} | "
                     f"{PACK_NOTES.get(name, '')} |")
    lines.append(f"| **All {len(names)} packs** | **{total[0]}** | **{total[1]}** | **{total[2]}** | | |")
    return "\n".join(lines) + "\n"


def load_pack(db, pack):
    """Load a pack. Safe to run twice. Refuses a pack with dangling or duplicate ids."""
    from .check import check_pack  # local import: check imports this module's types

    loaded = {r["id"] for r in rdb.run(db, "MATCH (s:Skill) RETURN s.id AS id")}
    loaded_miscs = {r["id"] for r in rdb.run(db, "MATCH (m:Misconception) RETURN m.id AS id")}
    bad = [p for p in check_pack(pack, external=loaded, external_misconceptions=loaded_miscs)
           if p.kind in ("dangling", "duplicate")]
    if bad:
        hint = (f"\nThis pack needs skills from: {', '.join(pack.depends_on)}. Load those packs first."
                if pack.depends_on else "")
        raise PackError("Pack not loaded:\n" + "\n".join("- " + p.message for p in bad) + hint)

    skills = [dict(s, search_text=stem_text(" ".join([s["name_en"], s["name_id"], s["keywords"]])),
                   **{c: (s.get(c) or "") for c in ANCHOR_COLUMNS})
              for s in pack.skills]
    anchored = [dict(s, ref=f"{s['anchor_framework']} {s['anchor_code']}") for s in skills if s["anchor_code"]]
    questions = [dict(q, search_text=stem_text(q["text"])) for q in pack.questions]
    options = [dict(o, correct=bool(o["is_correct"])) for o in pack.options]
    reveals = [o for o in pack.options if o["misconception_id"]]
    sourced = [{"id": m["id"], "ref": m.get("evidence_ref") or "", "status": m.get("evidence_status") or "",
                "url": (URL.findall(m.get("evidence_ref") or "") or [""])[0]}
               for m in pack.misconceptions if m.get("evidence_ref")]
    ids = lambda rows: [r["id"] for r in rows]

    with rdb.transaction(db):
        # Drop old links of what we are loading, so a changed pack replaces them instead of adding to them.
        rdb.run(db, "MATCH (s:Skill)-[r:REQUIRES|ANCHORED_IN]->() WHERE s.id IN $ids DELETE r", {"ids": ids(skills)})
        rdb.run(db, "MATCH (q:Question)-[r:TESTS|HAS_OPTION]->() WHERE q.id IN $ids DELETE r", {"ids": ids(questions)})
        rdb.run(db, "MATCH (o:Option)-[r:REVEALS]->() WHERE o.id IN $ids DELETE r", {"ids": ids(options)})
        rdb.run(db, "MATCH (m:Misconception)-[r:HINDERS|REPORTED_IN]->() WHERE m.id IN $ids DELETE r",
                {"ids": ids(pack.misconceptions)})

        rdb.run(db, "UNWIND $rows AS r MERGE (s:Skill {id:r.id}) SET s.name_en=r.name_en, s.name_id=r.name_id, "
                    "s.keywords=r.keywords, s.search_text=r.search_text", {"rows": skills})
        # Curriculum anchor: one Outcome node per framework code (e.g. CCSS Math 5.NF.1), shared by the skills on it.
        rdb.run(db, "UNWIND $rows AS r MERGE (o:Outcome {ref:r.ref}) SET o.framework=r.anchor_framework, "
                    "o.code=r.anchor_code, o.text=r.anchor_text, o.status=r.anchor_status "
                    "WITH o, r MATCH (s:Skill {id:r.id}) MERGE (s)-[:ANCHORED_IN]->(o)", {"rows": anchored})
        rdb.run(db, "UNWIND $rows AS r MERGE (m:Misconception {id:r.id}) SET m.description=r.description",
                {"rows": pack.misconceptions})
        rdb.run(db, "UNWIND $rows AS r MERGE (q:Question {id:r.id}) SET q.text=r.text, q.search_text=r.search_text",
                {"rows": questions})
        rdb.run(db, "UNWIND $rows AS r MERGE (o:Option {id:r.id}) SET o.label=r.label, o.text=r.text, o.correct=r.correct",
                {"rows": options})

        rdb.run(db, "UNWIND $rows AS r MATCH (a:Skill {id:r.skill_id}), (b:Skill {id:r.requires_id}) "
                    "MERGE (a)-[:REQUIRES]->(b)", {"rows": pack.requires})
        rdb.run(db, "UNWIND $rows AS r MATCH (m:Misconception {id:r.id}), (s:Skill {id:r.hinders_skill_id}) "
                    "MERGE (m)-[:HINDERS]->(s)", {"rows": pack.misconceptions})
        rdb.run(db, "UNWIND $rows AS r MATCH (q:Question {id:r.id}), (s:Skill {id:r.skill_id}) "
                    "MERGE (q)-[:TESTS]->(s)", {"rows": pack.questions})
        rdb.run(db, "UNWIND $rows AS r MATCH (q:Question {id:r.question_id}), (o:Option {id:r.id}) "
                    "MERGE (q)-[:HAS_OPTION]->(o)", {"rows": pack.options})
        rdb.run(db, "UNWIND $rows AS r MATCH (o:Option {id:r.id}), (m:Misconception {id:r.misconception_id}) "
                    "MERGE (o)-[:REVEALS]->(m)", {"rows": reveals})
        # Research evidence: one Source node per reference; its status says whether we opened it and checked the claim.
        rdb.run(db, "UNWIND $rows AS r MERGE (s:Source {ref:r.ref}) SET s.status=r.status, s.url=r.url "
                    "WITH s, r MATCH (m:Misconception {id:r.id}) MERGE (m)-[:REPORTED_IN]->(s)", {"rows": sourced})


def export_pack(db):
    """Read the pack back out of the graph (used by the baseline test)."""
    pack = Pack()
    pack.skills = [{"id": r["id"], "name_en": r["en"] or "", "name_id": r["idn"] or "", "keywords": r["kw"] or "",
                    "anchor_framework": r["fw"] or "", "anchor_code": r["code"] or "", "anchor_text": r["txt"] or "",
                    "anchor_status": r["st"] or ""}
                   for r in rdb.run(db, "MATCH (s:Skill) OPTIONAL MATCH (s)-[:ANCHORED_IN]->(o:Outcome) "
                                        "RETURN s.id AS id, s.name_en AS en, s.name_id AS idn, "
                                        "s.keywords AS kw, o.framework AS fw, o.code AS code, o.text AS txt, o.status AS st "
                                        "ORDER BY id")]
    pack.requires = [{"skill_id": r["a"], "requires_id": r["b"]}
                     for r in rdb.run(db, "MATCH (a:Skill)-[:REQUIRES]->(b:Skill) RETURN a.id AS a, b.id AS b ORDER BY a, b")]
    pack.misconceptions = [{"id": r["id"], "hinders_skill_id": r["s"], "description": r["d"],
                            "evidence_ref": r["ref"] or "", "evidence_status": r["st"] or ""}
                           for r in rdb.run(db, "MATCH (m:Misconception)-[:HINDERS]->(s:Skill) "
                                                "OPTIONAL MATCH (m)-[:REPORTED_IN]->(src:Source) "
                                                "RETURN m.id AS id, s.id AS s, m.description AS d, src.ref AS ref, "
                                                "src.status AS st ORDER BY id")]
    pack.questions = [{"id": r["id"], "skill_id": r["s"], "text": r["t"]}
                      for r in rdb.run(db, "MATCH (q:Question)-[:TESTS]->(s:Skill) "
                                           "RETURN q.id AS id, s.id AS s, q.text AS t ORDER BY id")]
    pack.options = [{"id": r["id"], "question_id": r["q"], "label": r["l"], "text": r["t"],
                     "is_correct": bool(r["c"]), "misconception_id": r["m"] or ""}
                    for r in rdb.run(db, "MATCH (q:Question)-[:HAS_OPTION]->(o:Option) "
                                         "OPTIONAL MATCH (o)-[:REVEALS]->(m:Misconception) "
                                         "RETURN o.id AS id, q.id AS q, o.label AS l, o.text AS t, o.correct AS c, "
                                         "m.id AS m ORDER BY id")]
    return pack


# ---------------------------------------------------------------- class answers

def read_answers(path):
    """Read an answers CSV: student_code, question_id, label (and an optional class_name, e.g. 6A)."""
    return _rows(path, ["student_code", "question_id", "label"])


def load_answers(db, rows, session="default"):
    """Record what each student chose. A new answer to the same question replaces the old one."""
    known = {(r["q"], r["l"]) for r in rdb.run(
        db, "MATCH (q:Question)-[:HAS_OPTION]->(o:Option) RETURN q.id AS q, o.label AS l")}
    problems, latest = [], {}
    for n, r in enumerate(rows, start=1):
        code, qid, label = (r.get("student_code") or "").strip(), (r.get("question_id") or "").strip(), \
            (r.get("label") or "").strip().upper()
        cls = (r.get("class_name") or "").strip()
        if not STUDENT_CODE.match(code):
            problems.append(f"row {n}: student code {code!r} must be 1-12 letters, digits, '-' or '_' (codes, not names)")
        elif cls and not CLASS_NAME.match(cls):
            problems.append(f"row {n}: class {cls!r} must be 1-12 letters, digits, '-' or '_' (for example 6A)")
        elif (qid, label) not in known:
            problems.append(f"row {n}: question {qid!r} has no option {label!r}")
        else:
            latest[(code, qid)] = {"student_code": code, "question_id": qid, "label": label, "class_name": cls}
    if problems:
        raise AnswerError("Answers not loaded:\n- " + "\n- ".join(problems))
    rows = list(latest.values())
    with rdb.transaction(db):
        rdb.run(db, "UNWIND $rows AS r MERGE (:Student {code:r.student_code})", {"rows": rows})
        rdb.run(db, "UNWIND $rows AS r MATCH (:Student {code:r.student_code})-[c:CHOSE]->(:Option)"
                    "<-[:HAS_OPTION]-(:Question {id:r.question_id}) WHERE c.session = $session DELETE c",
                {"rows": rows, "session": session})
        rdb.run(db, "UNWIND $rows AS r MATCH (st:Student {code:r.student_code}), "
                    "(:Question {id:r.question_id})-[:HAS_OPTION]->(o:Option {label:r.label}) "
                    "CREATE (st)-[:CHOSE {session:$session}]->(o)", {"rows": rows, "session": session})
        classed = [r for r in rows if r["class_name"]]
        rdb.run(db, "UNWIND $rows AS r MATCH (st:Student {code:r.student_code}) MERGE (c:Class {name:r.class_name}) "
                    "MERGE (st)-[:IN_CLASS]->(c)", {"rows": classed})
    return len(rows)
