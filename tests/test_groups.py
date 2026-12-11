import pytest

from conftest import CLASS_DEMO, FRACTIONS
from helpers import all_right, answers_for, tiny_pack
from rootgap.diagnose import Diagnoser
from rootgap.groups import class_view
from rootgap.pack import load_answers, load_pack, read_answers, read_pack


@pytest.fixture
def demo(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, read_answers(CLASS_DEMO))
    return mem


def groups_by_skill(view):
    return {g.skill_id: g for g in view.groups}


def test_demo_class_gets_groups_with_actions(demo):
    view = class_view(demo)
    g = groups_by_skill(view)
    assert g["F10"].students == ["S001", "S010"]
    assert g["F04"].students == ["S002"]
    assert g["F05"].students == ["S003", "S008"]
    assert g["F01"].students == ["S006"]
    assert g["F03"].students == ["S007"]
    assert g["F07"].students == ["S008"]
    assert g["F10"].action == ("Reteach Add and subtract fractions, different denominators (F10) "
                               "to these 2 students: S001, S010")
    assert g["F04"].action == "Reteach Equivalent fractions (F04) to this student: S002"


def test_groups_are_ordered_biggest_first_then_by_skill(demo):
    sizes = [(len(g.students), g.skill_id) for g in class_view(demo).groups]
    assert sizes == sorted(sizes, key=lambda t: (-t[0], t[1]))


def test_every_group_has_reasons(demo):
    for g in class_view(demo).groups:
        assert g.reasons and all(code in g.reasons for code in g.students)
        assert all(text for text in g.reasons.values())


def test_not_sure_students_are_listed_apart_with_a_follow_up(demo):
    view = class_view(demo)
    grouped = {c for g in view.groups for c in g.students}
    by_student = {n.student: n for n in view.not_sure}
    assert {"S005", "S009"} <= set(by_student)
    assert not ({"S005", "S009"} & grouped)
    assert by_student["S005"].followup.question_id == "F04Q1"
    assert by_student["S009"].followup.question_id == "F01Q1"
    assert by_student["S005"].root == "F10"


def test_one_slip_and_no_answers_are_kept_out_of_groups(demo):
    view = class_view(demo)
    assert view.no_gap == ["S004"]
    grouped = {c for g in view.groups for c in g.students}
    assert "S004" not in grouped


def test_same_score_different_gap(demo):
    """The demo hook: two students, same score, different likely root."""
    view = class_view(demo)
    by_score = {}
    for row in view.students:
        if len(row.likely_roots) == 1:
            by_score.setdefault(row.score, []).append(row)
    pairs = [(a, b) for rows in by_score.values() for a in rows for b in rows
             if a.student < b.student and a.likely_roots != b.likely_roots]
    assert pairs, "the demo class needs two students with equal score and different likely roots"
    assert ("S001", "S003") in {(a.student, b.student) for a, b in pairs}


def test_a_student_with_two_likely_roots_is_in_two_groups(demo):
    g = groups_by_skill(class_view(demo))
    assert "S008" in g["F05"].students and "S008" in g["F07"].students


def test_not_sure_finding_never_goes_in_a_reteach_group(mem):
    skills = {"A": [], "B": ["A"]}
    pack = tiny_pack(skills)
    load_pack(mem, pack)
    load_answers(mem, answers_for("S1", {"B1": "B", "B2": "B", "B3": "B"}) + all_right(pack, "S2", {"B1": "B", "B2": "B", "B3": "B"}))
    view = class_view(mem)
    assert [(g.skill_id, g.students) for g in view.groups] == [("B", ["S2"])]
    assert [n.student for n in view.not_sure] == ["S1"]


def test_empty_class(mem):
    load_pack(mem, tiny_pack({"A": []}))
    view = class_view(mem)
    assert view.groups == [] and view.not_sure == [] and view.students == []
