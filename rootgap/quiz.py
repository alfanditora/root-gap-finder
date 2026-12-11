"""A teacher's own quiz: import it, suggest a skill per question with full-text search, the teacher confirms, load it.

Quiz CSV (UTF-8):  question_id,text,option_a,option_b,option_c,option_d,correct[,skill_id]
  - 2 to 4 options; `correct` is the letter of the right option (A-D).
  - `skill_id` is empty at first. `rootgap quiz suggest` fills in the best suggestion for the teacher to check;
    `rootgap quiz add` refuses any row whose skill_id is still empty or unknown.
Teacher questions have no option-to-misconception links, so a wrong answer counts only against the skill the question
tests. That is weaker evidence than the pack's questions and gives more "not sure yet".
"""
import csv
import io
import re
from dataclasses import dataclass, field

from . import db as rdb
from .search import search
from .text import stem_text

LABELS = "ABCD"
QUIZ_ID = re.compile(r"^[A-Za-z0-9_-]{1,20}$")
WEAK_EVIDENCE = ("Warning: these questions have no option-to-misconception links. A wrong answer only counts against "
                 "the skill the question tests, so this is weaker evidence than the pack's questions and you will see "
                 "more \"not sure yet\". Add pack questions on the earlier skills, or misconception links, to firm it up.")


class QuizError(Exception):
    pass


@dataclass
class Coverage:
    name: str
    questions: int
    tested: dict = field(default_factory=dict)       # skill id -> number of quiz questions
    untested: list = field(default_factory=list)     # skill ids the quiz does not test
    without_misconception_links: int = 0


def parse_quiz(text):
    """Read a quiz CSV from text. Raises QuizError listing every problem."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    need = ["question_id", "text", "option_a", "option_b", "correct"]
    missing = [c for c in need if c not in (reader.fieldnames or [])]
    if missing:
        raise QuizError("The first line must have the columns: question_id,text,option_a,option_b,option_c,option_d,"
                        f"correct (missing: {', '.join(missing)})")
    rows, problems, seen = [], [], set()
    for n, r in enumerate(reader, start=2):
        r = {k: (v or "").strip() for k, v in r.items() if k}
        qid = r.get("question_id", "")
        options = [(l, r.get(f"option_{l.lower()}", "")) for l in LABELS if r.get(f"option_{l.lower()}", "")]
        correct = r.get("correct", "").upper()
        if not QUIZ_ID.match(qid):
            problems.append(f"line {n}: question id {qid!r} must be 1-20 letters, digits, '-' or '_'")
        elif qid in seen:
            problems.append(f"line {n}: question id {qid} appears twice")
        elif not r.get("text"):
            problems.append(f"line {n}: question {qid} has no text")
        elif len(options) < 2:
            problems.append(f"line {n}: question {qid} needs at least two options")
        elif correct not in [l for l, _ in options]:
            problems.append(f"line {n}: question {qid}: correct must be the letter of one of its options, not {correct!r}")
        else:
            seen.add(qid)
            rows.append({"id": qid, "text": r["text"], "options": options, "correct": correct,
                         "skill_id": r.get("skill_id", "").upper()})
    if problems:
        raise QuizError("Quiz not read:\n- " + "\n- ".join(problems))
    if not rows:
        raise QuizError("The quiz has no questions.")
    return rows


def read_quiz(path):
    with open(path, encoding="utf-8-sig") as f:
        return parse_quiz(f.read())


def suggest(db, rows):
    """[(row, SearchResult)]: up to three skills per question. A guide only; the teacher decides."""
    return [(r, search(db, r["text"])) for r in rows]


def suggested_csv(rows, results):
    """The quiz again, with skill_id filled from the best suggestion (empty when nothing matched) for checking."""
    out = io.StringIO()
    cols = ["question_id", "text", "option_a", "option_b", "option_c", "option_d", "correct", "skill_id", "suggested"]
    w = csv.DictWriter(out, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    for r, res in results:
        opts = dict(r["options"])
        w.writerow({"question_id": r["id"], "text": r["text"], **{f"option_{l.lower()}": opts.get(l, "") for l in LABELS},
                    "correct": r["correct"],
                    "skill_id": r["skill_id"] or (res.suggestions[0].skill_id if res.suggestions else ""),
                    "suggested": " ".join(s.skill_id for s in res.suggestions)})
    return out.getvalue()


def add_quiz(db, rows, name):
    """Load confirmed questions as (:Quiz)-[:INCLUDES]->(:Question)-[:TESTS]->(:Skill). Safe to run twice."""
    if not QUIZ_ID.match(name or ""):
        raise QuizError("A quiz name has 1-20 letters, digits, '-' or '_'.")
    skills = {r["id"] for r in rdb.run(db, "MATCH (s:Skill) RETURN s.id AS id")}
    owned = {r["id"]: r["quiz"] for r in rdb.run(
        db, "MATCH (q:Question) WHERE q.id IN $ids OPTIONAL MATCH (z:Quiz)-[:INCLUDES]->(q) RETURN q.id AS id, z.name AS quiz",
        {"ids": [r["id"] for r in rows]})}
    problems = []
    for r in rows:
        if not r["skill_id"]:
            problems.append(f"{r['id']}: no skill confirmed yet (fill in skill_id; run `rootgap quiz suggest` for ideas)")
        elif r["skill_id"] not in skills:
            problems.append(f"{r['id']}: unknown skill {r['skill_id']}")
        if r["id"] in owned and owned[r["id"]] != name:
            problems.append(f"{r['id']}: this id is already used by "
                            + (f"quiz {owned[r['id']]}" if owned[r["id"]] else "the skill pack") + "; pick another id")
    if problems:
        raise QuizError("Quiz not loaded:\n- " + "\n- ".join(problems))

    questions = [{"id": r["id"], "text": r["text"], "skill_id": r["skill_id"], "search_text": stem_text(r["text"])}
                 for r in rows]
    options = [{"id": f"{r['id']}{l}", "question_id": r["id"], "label": l, "text": t, "correct": l == r["correct"]}
               for r in rows for l, t in r["options"]]
    ids = [q["id"] for q in questions]
    with rdb.transaction(db):
        rdb.run(db, "MATCH (q:Question)-[r:TESTS]->() WHERE q.id IN $ids DELETE r", {"ids": ids})
        rdb.run(db, "MATCH (q:Question)-[:HAS_OPTION]->(o:Option) WHERE q.id IN $ids "
                    "AND NOT EXISTS { MATCH (o)<-[:CHOSE]-() } DETACH DELETE o", {"ids": ids})
        rdb.run(db, "MATCH (q:Question)-[r:HAS_OPTION]->() WHERE q.id IN $ids DELETE r", {"ids": ids})
        rdb.run(db, "MERGE (z:Quiz {name:$name})", {"name": name})
        rdb.run(db, "UNWIND $rows AS r MERGE (q:Question {id:r.id}) SET q.text=r.text, q.search_text=r.search_text, "
                    "q.source='teacher' WITH q, r MATCH (s:Skill {id:r.skill_id}), (z:Quiz {name:$name}) "
                    "MERGE (q)-[:TESTS]->(s) MERGE (z)-[:INCLUDES]->(q)", {"rows": questions, "name": name})
        rdb.run(db, "UNWIND $rows AS r MERGE (o:Option {id:r.id}) SET o.label=r.label, o.text=r.text, o.correct=r.correct "
                    "WITH o, r MATCH (q:Question {id:r.question_id}) MERGE (q)-[:HAS_OPTION]->(o)", {"rows": options})
    return coverage(db, name)


def coverage(db, name):
    """Which skills the quiz tests, and which it does not (a graph query over the quiz)."""
    tested = {r["id"]: r["n"] for r in rdb.run(
        db, "MATCH (:Quiz {name:$name})-[:INCLUDES]->(q:Question)-[:TESTS]->(s:Skill) RETURN s.id AS id, count(q) AS n",
        {"name": name})}
    untested = [r["id"] for r in rdb.run(
        db, "MATCH (s:Skill) WHERE NOT EXISTS { MATCH (:Quiz {name:$name})-[:INCLUDES]->(:Question)-[:TESTS]->(s) } "
            "RETURN s.id AS id ORDER BY id", {"name": name})]
    plain = rdb.run(db, "MATCH (:Quiz {name:$name})-[:INCLUDES]->(q:Question) "
                        "WHERE NOT EXISTS { MATCH (q)-[:HAS_OPTION]->(:Option)-[:REVEALS]->(:Misconception) } "
                        "RETURN count(q) AS n", {"name": name})[0]["n"]
    return Coverage(name, sum(tested.values()), tested, untested, plain)


def format_coverage(cov, names=None):
    names = names or {}
    lines = [f"Quiz {cov.name}: {cov.questions} questions loaded."]
    lines.append("Skills it tests: " + ", ".join(f"{s} ({n})" for s, n in sorted(cov.tested.items())))
    if cov.untested:
        lines.append("Your quiz does not test these skills, so a gap there cannot be seen:")
        lines += [f"  {s} {names.get(s, '')}".rstrip() for s in cov.untested]
    if cov.without_misconception_links:
        lines += ["", WEAK_EVIDENCE]
    return "\n".join(lines)


def format_suggestions(results):
    lines = []
    for r, res in results:
        lines.append(f"{r['id']}: {r['text']}")
        if res.suggestions:
            lines.append("  suggested: " + "; ".join(f"{s.skill_id} {s.name}" for s in res.suggestions))
        else:
            lines.append("  suggested: none - pick a skill yourself (rootgap search shows the full list)")
    return "\n".join(lines)
