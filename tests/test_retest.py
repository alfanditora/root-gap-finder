"""Retest loop (item 5): answers entered after reteaching, compared with the first quiz."""
import os

import pytest

from conftest import FRACTIONS, ROOT
from helpers import all_right, answers_for, tiny_pack
from rootgap import db as rdb
from rootgap.cli import main
from rootgap.pack import load_answers, load_pack, read_answers, read_pack
from rootgap.retest import compare, format_retest
from rootgap.web import App

CHAIN = {"A": [], "B": ["A"], "C": ["B"]}
CLASSES = os.path.join(ROOT, "examples", "classes")


def wrong(skill, n=3):
    return {f"{skill}{i}": "B" for i in range(1, n + 1)}


@pytest.fixture
def tiny(mem):
    pack = tiny_pack(CHAIN)
    load_pack(mem, pack)
    before = (all_right(pack, "S1", wrong("B")) + all_right(pack, "S2", wrong("B"))
              + all_right(pack, "S3", wrong("A")) + all_right(pack, "S4", wrong("B")) + all_right(pack, "S5", wrong("B")))
    load_answers(mem, before)
    after = (answers_for("S1", {"B1": "A", "B2": "A", "B3": "A"})                 # fixed
             + answers_for("S2", wrong("B"))                                       # still wrong
             + answers_for("S3", {"A1": "A", "A2": "A", "A3": "A", **wrong("C")})  # A fixed, C now wrong
             + answers_for("S5", {"C1": "A"}))                                     # B not asked again
    load_answers(mem, after, session="retest")
    return mem


def by_student(changes):
    return {c.student: c for c in changes}


def test_cleared_remaining_and_new(tiny):
    ch = by_student(compare(tiny, "default", "retest"))
    assert ch["S1"].cleared == ["B"] and ch["S1"].remaining == [] and ch["S1"].new == []
    assert ch["S2"].remaining == [("B", "gap")] and ch["S2"].cleared == []
    assert ch["S3"].cleared == ["A"]
    assert ch["S3"].new == [("C", "not_sure")]          # C's earlier skill B was not re-asked: not sure yet
    assert ch["S3"].new_followups and ch["S3"].new_followups[0].question_id.startswith("B")


def test_not_retested_is_never_called_cleared(tiny):
    ch = by_student(compare(tiny, "default", "retest"))
    assert ch["S4"].absent and ch["S4"].cleared == [] and ch["S4"].not_retested == ["B"]
    assert ch["S5"].cleared == [] and ch["S5"].not_retested == ["B"]


def test_format_retest_uses_plain_words(tiny):
    text = format_retest(compare(tiny, "default", "retest"), "default", "retest")
    for word in ("Cleared", "Remaining", "New", "Not retested"):
        assert word in text
    assert "S3" in text and "not sure yet" in text


def test_retest_by_class(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, read_answers(os.path.join(CLASSES, "answers.csv")))
    load_answers(mem, read_answers(os.path.join(CLASSES, "retest_6A.csv")), session="retest")
    ch = compare(mem, "default", "retest", class_name="6A")
    assert ch and all(c.student.startswith("6A") for c in ch)
    assert any(c.cleared for c in ch) and any(c.remaining for c in ch) and any(c.new for c in ch)
    with pytest.raises(ValueError):
        compare(mem, "default", "retest", class_name="9Z")


def test_same_session_or_unknown_session_is_an_error(tiny):
    with pytest.raises(ValueError):
        compare(tiny, "retest", "retest")
    with pytest.raises(ValueError):
        compare(tiny, "default", "nope")


def test_cli_retest(tmp_path, capsys):
    store = str(tmp_path / "r.rl")
    assert main(["load", FRACTIONS, "--db", store]) == 0
    assert main(["answers", os.path.join(CLASSES, "answers.csv"), "--db", store]) == 0
    assert main(["answers", os.path.join(CLASSES, "retest_6A.csv"), "--db", store, "--session", "retest"]) == 0
    capsys.readouterr()
    assert main(["retest", "--after", "retest", "--class", "6A", "--db", store]) == 0
    out = capsys.readouterr().out
    assert "Cleared" in out and "Remaining" in out and "New" in out
    assert main(["retest", "--after", "nope", "--db", store]) == 1


def test_web_retest_page(tiny):
    app = App(tiny)
    r = app.handle("GET", "/retest", {"after": ["retest"]}, {}, {})
    body = r.body.decode("utf-8")
    assert r.status == 200 and "Cleared" in body and "S1" in body
    r = app.handle("GET", "/retest", {}, {}, {})
    assert r.status == 200 and "retest" in r.body.decode("utf-8")          # pick a session
    assert app.handle("GET", "/retest", {"after": ["<x>"]}, {}, {}).status == 400


def test_web_paste_retest_answers_into_a_session(tiny):
    app = App(tiny)
    r = app.handle("POST", "/import", {}, {"csv": ["student_code,question_id,label\nS4,B1,A\nS4,B2,A\nS4,B3,A"],
                                          "session": ["retest"]}, {})
    assert r.status == 303
    assert "S4" in {c.student for c in compare(tiny, "default", "retest") if c.cleared == ["B"]}
    assert app.handle("POST", "/import", {}, {"csv": ["student_code,question_id,label\nS4,B1,A"],
                                              "session": ["bad session!"]}, {}).status == 400


def test_shipped_class_store_has_the_retest():
    d = rdb.open_db(os.path.join(ROOT, "data", "classes.rl"), read_only=True)
    try:
        assert any(c.cleared for c in compare(d, "default", "retest", class_name="6A"))
    finally:
        d.close()
