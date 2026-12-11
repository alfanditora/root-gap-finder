"""A teacher's own quiz (item 6): import, suggest a skill per question, teacher confirms, coverage and evidence warning."""
import csv
import io
import os

import pytest

from conftest import FRACTIONS, ROOT
from helpers import answers_for
from rootgap import db as rdb
from rootgap.cli import main
from rootgap.diagnose import Diagnoser
from rootgap.pack import load_answers, load_pack, read_pack
from rootgap.quiz import WEAK_EVIDENCE, QuizError, add_quiz, format_coverage, parse_quiz, suggest, suggested_csv
from rootgap.web import App

EXAMPLE = os.path.join(ROOT, "examples", "my_quiz.csv")
HEAD = "question_id,text,option_a,option_b,option_c,option_d,correct"


def quiz(*lines, head=HEAD):
    return parse_quiz("\n".join([head, *lines]))


def test_parse_the_example_quiz():
    rows = parse_quiz(open(EXAMPLE, encoding="utf-8").read())
    assert len(rows) >= 5
    r = rows[0]
    assert r["id"] and r["text"] and r["correct"] in [l for l, _ in r["options"]]


@pytest.mark.parametrize("line,why", [
    ("T1,1/2 + 1/3 = ?,5/6,2/5,,,E", "correct"),         # correct option is not one of the options
    ("T1,1/2 + 1/3 = ?,5/6,,,,A", "options"),            # fewer than two options
    ("T 1,1/2 + 1/3 = ?,5/6,2/5,,,A", "id"),             # bad id
    (",1/2 + 1/3 = ?,5/6,2/5,,,A", "id"),
])
def test_bad_rows_are_refused_with_a_reason(line, why):
    with pytest.raises(QuizError) as e:
        quiz(line)
    assert why in str(e.value).lower()


def test_duplicate_ids_are_refused():
    with pytest.raises(QuizError):
        quiz("T1,a,1,2,,,A", "T1,b,1,2,,,A")


def test_suggestions_use_full_text_search(fractions_db):
    rows = quiz("T1,1/3 + 1/4 = ?,2/7,7/12,2/12,1/12,B", "T2,Sederhanakan 12/16,3/4,6/8,12/4,4/3,A", "T3,???,1,2,,,A")
    got = {r["id"]: res for r, res in suggest(fractions_db, rows)}
    assert got["T1"].suggestions[0].skill_id == "F10"
    assert got["T2"].suggestions[0].skill_id == "F06"
    assert got["T3"].suggestions == []


def test_suggested_csv_prefills_skill_for_the_teacher_to_check(fractions_db):
    rows = quiz("T1,1/3 + 1/4 = ?,2/7,7/12,2/12,1/12,B", "T3,???,1,2,,,A")
    out = list(csv.DictReader(io.StringIO(suggested_csv(rows, suggest(fractions_db, rows)))))
    assert out[0]["skill_id"] == "F10" and "F10" in out[0]["suggested"]
    assert out[1]["skill_id"] == ""                       # no guess when nothing matched
    again = parse_quiz(suggested_csv(rows, suggest(fractions_db, rows)))
    assert again[0]["skill_id"] == "F10"


def test_add_refuses_unconfirmed_or_unknown_skills(fractions_db):
    with pytest.raises(QuizError) as e:
        add_quiz(fractions_db, quiz("T1,1/3 + 1/4 = ?,2/7,7/12,,,B"), "mine")
    assert "T1" in str(e.value) and "skill" in str(e.value).lower()
    rows = quiz("T1,1/3 + 1/4 = ?,2/7,7/12,,,B,F99", head=HEAD + ",skill_id")
    with pytest.raises(QuizError):
        add_quiz(fractions_db, rows, "mine")


def test_add_refuses_an_id_that_belongs_to_the_pack(fractions_db):
    with pytest.raises(QuizError):
        add_quiz(fractions_db, quiz("F10Q1,1/3 + 1/4 = ?,2/7,7/12,,,B,F10", head=HEAD + ",skill_id"), "mine")


def test_add_loads_questions_reports_coverage_and_can_be_diagnosed(fractions_db):
    rows = quiz("T1,1/3 + 1/4 = ?,2/7,7/12,,,B,F10", "T2,1/5 + 1/2 = ?,2/7,7/10,,,B,F10",
                "T3,2/3 - 1/4 = ?,5/12,1/1,,,A,F10", "T4,Sederhanakan 12/16,3/4,6/8,,,A,F06", head=HEAD + ",skill_id")
    cov = add_quiz(fractions_db, rows, "mine")
    assert cov.questions == 4 and cov.tested == {"F10": 3, "F06": 1}
    assert "F01" in cov.untested and "F10" not in cov.untested and len(cov.untested) == 10
    assert cov.without_misconception_links == 4
    n = rdb.run(fractions_db, "MATCH (:Quiz {name:'mine'})-[:INCLUDES]->(q:Question)-[:TESTS]->(:Skill) RETURN count(q) AS n")
    assert n[0]["n"] == 4
    assert rdb.run(fractions_db, "MATCH (:Quiz {name:'mine'})-[:INCLUDES]->()-[:HAS_OPTION]->()-[:REVEALS]->() "
                                 "RETURN count(*) AS n")[0]["n"] == 0
    add_quiz(fractions_db, rows, "mine")                  # loading twice does not duplicate
    assert rdb.run(fractions_db, "MATCH (q:Question {id:'T1'})-[r:HAS_OPTION]->() RETURN count(r) AS n")[0]["n"] == 2
    load_answers(fractions_db, answers_for("X1", {"T1": "A", "T2": "A", "T3": "B", "T4": "A"}))
    d = Diagnoser(fractions_db).diagnose("X1")
    assert d.statuses["F10"].status == "gap"
    assert d.likely_roots == []                           # no misconception links: earlier skills unchecked, not sure yet
    assert d.findings and d.findings[0].root == "F10"


def test_coverage_text_warns_about_weaker_evidence(fractions_db):
    rows = quiz("T1,1/3 + 1/4 = ?,2/7,7/12,,,B,F10", head=HEAD + ",skill_id")
    text = format_coverage(add_quiz(fractions_db, rows, "mine"), {"F01": "Fraction as equal parts of a whole"})
    assert "not test" in text.lower() and "F01" in text
    assert WEAK_EVIDENCE in text
    assert "weaker evidence" in WEAK_EVIDENCE.lower() and "not sure yet" in WEAK_EVIDENCE.lower()


def test_cli_quiz_suggest_then_add(tmp_path, capsys):
    store = str(tmp_path / "q.rl")
    assert main(["load", FRACTIONS, "--db", store]) == 0
    out_csv = str(tmp_path / "checked.csv")
    assert main(["quiz", "suggest", EXAMPLE, "--db", store, "--out", out_csv]) == 0
    text = capsys.readouterr().out
    assert "suggested" in text.lower() and os.path.exists(out_csv)
    with open(out_csv, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    missing = [r for r in rows if not r["skill_id"]]
    for r in missing:                                     # the teacher fills in what search could not
        r["skill_id"] = "F01"
    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    assert main(["quiz", "add", out_csv, "--name", "mine", "--db", store]) == 0
    text = capsys.readouterr().out
    assert "does not test" in text and WEAK_EVIDENCE in text
    assert main(["quiz", "add", EXAMPLE, "--name", "mine", "--db", store]) == 1   # skill_id not confirmed


def test_web_quiz_suggest_and_confirm(fractions_db):
    app = App(fractions_db)
    assert app.handle("GET", "/quiz", {}, {}, {}).status == 200
    text = "\n".join([HEAD, "T1,1/3 + 1/4 = ?,2/7,7/12,,,B", "T2,Sederhanakan 12/16,3/4,6/8,,,A"])
    r = app.handle("POST", "/quiz", {}, {"csv": [text]}, {})
    body = r.body.decode("utf-8")
    assert r.status == 200 and 'name="skill_T1"' in body and 'value="F10" selected' in body
    r = app.handle("POST", "/quiz/add", {}, {"csv": [text], "name": ["mine"], "skill_T1": ["F10"], "skill_T2": ["F06"]}, {})
    body = r.body.decode("utf-8")
    assert r.status == 200 and "does not test" in body and "weaker evidence" in body.lower()
    r = app.handle("POST", "/quiz/add", {}, {"csv": [text], "name": ["mine"], "skill_T1": ["F10"]}, {})
    assert r.status == 400                                # T2 not confirmed
