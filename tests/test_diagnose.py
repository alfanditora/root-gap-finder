"""Diagnosis rules, tested on tiny made-up packs so each rule is visible."""
import pytest

from helpers import all_right, answers_for, tiny_pack
from rootgap.diagnose import Diagnoser
from rootgap.pack import load_answers, load_pack

CHAIN = {"A": [], "B": ["A"], "C": ["B"]}   # C needs B, B needs A


def setup(db, skills, answers, cross=None, session="default"):
    pack = tiny_pack(skills, cross=cross)
    load_pack(db, pack)
    load_answers(db, answers, session=session)
    return pack


def wrong_on(skill, label="B", n=3):
    return {f"{skill}{i}": label for i in range(1, n + 1)}


def test_single_gap_is_found_with_evidence(mem):
    pack = tiny_pack(CHAIN)
    setup(mem, CHAIN, all_right(pack, "S1", wrong_on("C")))
    d = Diagnoser(mem).diagnose("S1")
    assert d.outcome == "findings"
    assert d.statuses["C"].status == "gap" and d.statuses["B"].status == "ok"
    [f] = d.findings
    assert (f.root, f.result) == ("C", "likely")
    assert [p["status"] for p in f.prereqs] == ["ok"]
    assert len(f.evidence) == 3
    e = f.evidence[0]
    assert (e.question_id, e.chosen_label, e.skill_id, e.path) == ("C1", "B", "C", ["C"])
    assert e.misconception_id == "mC"
    assert f.followup is None


def test_deep_gap_names_the_lowest_skill_and_shows_the_path(mem):
    pack = tiny_pack(CHAIN)
    wrong = {**wrong_on("A"), **wrong_on("B"), **wrong_on("C")}
    setup(mem, CHAIN, all_right(pack, "S1", wrong))
    d = Diagnoser(mem).diagnose("S1")
    [f] = d.findings
    assert (f.root, f.result) == ("A", "likely")
    paths = {tuple(e.path) for e in f.evidence}
    assert paths == {("A",), ("B", "A"), ("C", "B", "A")}


def test_two_roots_are_both_reported(mem):
    skills = {"A": [], "B": [], "C": ["A"], "D": ["B"]}
    pack = tiny_pack(skills)
    setup(mem, skills, all_right(pack, "S1", {**wrong_on("A"), **wrong_on("B")}))
    d = Diagnoser(mem).diagnose("S1")
    assert [(f.root, f.result) for f in d.findings] == [("A", "likely"), ("B", "likely")]


def test_one_slip_is_not_a_gap(mem):
    pack = tiny_pack(CHAIN)
    setup(mem, CHAIN, all_right(pack, "S1", {"C1": "B"}))
    d = Diagnoser(mem).diagnose("S1")
    assert d.statuses["C"].status == "ok"
    assert d.outcome == "no_gap" and d.findings == []


def test_no_answers_says_not_enough_answers(mem):
    load_pack(mem, tiny_pack(CHAIN))
    assert Diagnoser(mem).diagnose("NOBODY").outcome == "no_answers"


@pytest.mark.parametrize("right,wrong,expected", [
    (0, 0, "untested"), (3, 0, "ok"), (1, 0, "ok"), (2, 1, "ok"), (1, 2, "gap"), (0, 3, "gap"),
    (0, 2, "gap"), (0, 1, "unsure"), (1, 1, "unsure"), (2, 2, "unsure"), (3, 2, "ok"),
])
def test_status_rule(right, wrong, expected):
    from rootgap.diagnose import status_of
    assert status_of(right, wrong) == expected


def test_untested_prerequisite_makes_it_not_sure_and_asks_about_the_prerequisite(mem):
    pack = tiny_pack(CHAIN)
    setup(mem, CHAIN, answers_for("S1", {f"C{i}": "B" for i in (1, 2, 3)}))
    [f] = Diagnoser(mem).diagnose("S1").findings
    assert (f.root, f.result) == ("C", "not_sure")
    assert f.prereqs == [{"id": "B", "name": "Skill B", "status": "untested"}]
    assert (f.followup.question_id, f.followup.skill_id) == ("B1", "B")
    assert not f.check_by_hand


def test_unsure_root_with_good_prerequisites_asks_about_the_root(mem):
    pack = tiny_pack(CHAIN)
    answers = all_right(pack, "S1", {})
    answers = [a for a in answers if a["question_id"] in {"A1", "A2", "A3", "B1"}]
    answers[3]["label"] = "B"                         # B1 wrong; B2, B3 unanswered
    setup(mem, CHAIN, answers)
    [f] = Diagnoser(mem).diagnose("S1").findings
    assert (f.root, f.result) == ("B", "not_sure")
    assert f.followup.question_id == "B2" and f.followup.skill_id == "B"


def test_wrong_answer_that_hurts_another_skill_counts_there_too(mem):
    skills = {"A": [], "B": ["A"]}
    pack = tiny_pack(skills, cross={"B": "A"})
    # picks option D on every B question: wrong on B and, through the misconception, wrong on A.
    answers = all_right(pack, "S1", {f"B{i}": "D" for i in (1, 2, 3)})
    answers = [a for a in answers if a["question_id"].startswith("B")]
    load_pack(mem, pack)
    load_answers(mem, answers)
    d = Diagnoser(mem).diagnose("S1")
    assert d.statuses["A"].wrong == 3 and d.statuses["A"].right == 0
    assert d.statuses["B"].wrong == 3
    [f] = d.findings
    assert (f.root, f.result) == ("A", "likely")
    via = [e for e in f.evidence if e.skill_id == "A"]
    assert via and all(e.misconception_id == "xB" and e.question_id.startswith("B") for e in via)


def test_everything_answered_but_root_still_unsure_means_check_by_hand(mem):
    skills = {"A": [], "B": ["A"]}
    pack = tiny_pack(skills, cross={"B": "A"})
    # A right x3, plus B wrong x3 via D: A ends with right 3, wrong 3 -> unsure.
    answers = all_right(pack, "S1", {f"B{i}": "D" for i in (1, 2, 3)})
    load_pack(mem, pack)
    load_answers(mem, answers)
    d = Diagnoser(mem).diagnose("S1")
    assert d.statuses["A"].status == "unsure"
    [f] = d.findings
    assert (f.root, f.result) == ("A", "not_sure")
    assert f.followup is None and f.check_by_hand


def test_score_counts_correct_answers(mem):
    pack = tiny_pack(CHAIN)
    setup(mem, CHAIN, all_right(pack, "S1", wrong_on("C")))
    d = Diagnoser(mem).diagnose("S1")
    assert (d.score, d.answered) == (6, 9)


def test_sessions_are_separate(mem):
    pack = tiny_pack(CHAIN)
    load_pack(mem, pack)
    load_answers(mem, all_right(pack, "S1", wrong_on("C")), session="mon")
    load_answers(mem, all_right(pack, "S1"), session="fri")
    assert Diagnoser(mem, session="mon").diagnose("S1").outcome == "findings"
    assert Diagnoser(mem, session="fri").diagnose("S1").outcome == "no_gap"


def test_students_lists_everyone_with_answers(mem):
    pack = tiny_pack(CHAIN)
    load_pack(mem, pack)
    load_answers(mem, all_right(pack, "S2") + all_right(pack, "S1"))
    assert Diagnoser(mem).students() == ["S1", "S2"]
