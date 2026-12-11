import pytest

from conftest import FRACTIONS
from helpers import all_right, tiny_pack
from rootgap import db as rdb
from rootgap.pack import AnswerError, PackError, export_pack, load_answers, load_pack, read_pack

PLAN_REQUIRES = {
    "F01": [], "F02": ["F01"], "F03": [], "F04": ["F02", "F03"], "F05": ["F03"],
    "F06": ["F04", "F03"], "F07": ["F01"], "F08": ["F07", "F04", "F05"], "F09": ["F01"],
    "F10": ["F09", "F04", "F05"], "F11": ["F02", "F09"], "F12": ["F09", "F03"],
}


def count(db, cypher):
    return rdb.run(db, cypher)[0]["n"]


def test_fraction_pack_matches_the_plan_table():
    pack = read_pack(FRACTIONS)
    assert sorted(s["id"] for s in pack.skills) == sorted(PLAN_REQUIRES)
    got = {}
    for r in pack.requires:
        got.setdefault(r["skill_id"], []).append(r["requires_id"])
    assert {k: sorted(v) for k, v in got.items()} == {k: sorted(v) for k, v in PLAN_REQUIRES.items() if v}


def test_fraction_pack_has_three_or_more_questions_per_skill():
    pack = read_pack(FRACTIONS)
    per = {}
    for q in pack.questions:
        per[q["skill_id"]] = per.get(q["skill_id"], 0) + 1
    assert all(per.get(s["id"], 0) >= 3 for s in pack.skills), per


def test_fraction_pack_has_the_example_misconception():
    pack = read_pack(FRACTIONS)
    hits = [m for m in pack.misconceptions if m["hinders_skill_id"] == "F10" and "denominator" in m["description"].lower()]
    assert hits


def test_correct_flag_is_read_as_a_boolean():
    pack = read_pack(FRACTIONS)
    assert all(isinstance(o["is_correct"], bool) for o in pack.options)


def test_loading_twice_does_not_duplicate(mem):
    pack = read_pack(FRACTIONS)
    load_pack(mem, pack)
    first = {k: count(mem, f"MATCH (n:{k}) RETURN count(n) AS n") for k in ("Skill", "Question", "Option", "Misconception")}
    rels1 = count(mem, "MATCH ()-[r]->() RETURN count(r) AS n")
    load_pack(mem, pack)
    second = {k: count(mem, f"MATCH (n:{k}) RETURN count(n) AS n") for k in ("Skill", "Question", "Option", "Misconception")}
    assert first == second
    assert rels1 == count(mem, "MATCH ()-[r]->() RETURN count(r) AS n")
    assert first["Skill"] == 12


def test_reload_with_a_changed_misconception_link_replaces_it(mem):
    pack = tiny_pack({"A": []})
    load_pack(mem, pack)
    for o in pack.options:
        if o["id"] == "A1B":
            o["misconception_id"] = ""
    load_pack(mem, pack)
    n = count(mem, "MATCH (:Option {id:'A1B'})-[r:REVEALS]->() RETURN count(r) AS n")
    assert n == 0


def test_dangling_ids_are_refused_and_nothing_is_loaded(mem):
    pack = tiny_pack({"A": [], "B": ["A"]})
    pack.requires.append({"skill_id": "B", "requires_id": "ZZ"})
    with pytest.raises(PackError) as e:
        load_pack(mem, pack)
    assert "ZZ" in str(e.value)
    assert count(mem, "MATCH (n) RETURN count(n) AS n") == 0


def test_export_round_trips(mem):
    pack = read_pack(FRACTIONS)
    load_pack(mem, pack)
    out = export_pack(mem)
    key = lambda rows, k: sorted(rows, key=lambda r: tuple(str(r[x]) for x in k))
    assert key(out.skills, ["id"]) == key(pack.skills, ["id"])
    assert key(out.requires, ["skill_id", "requires_id"]) == key(pack.requires, ["skill_id", "requires_id"])
    assert key(out.misconceptions, ["id"]) == key(pack.misconceptions, ["id"])
    assert key(out.questions, ["id"]) == key(pack.questions, ["id"])
    assert key(out.options, ["id"]) == key(pack.options, ["id"])


# ---- answers ----

def test_answers_load_and_replace(mem):
    pack = tiny_pack({"A": []})
    load_pack(mem, pack)
    load_answers(mem, [{"student_code": "S1", "question_id": "A1", "label": "b"}])
    load_answers(mem, [{"student_code": "S1", "question_id": "A1", "label": "A"}])
    rows = rdb.run(mem, "MATCH (:Student {code:'S1'})-[c:CHOSE]->(o:Option) RETURN o.label AS l, c.session AS s")
    assert rows == [{"l": "A", "s": "default"}]


def test_unknown_question_or_label_is_refused_and_nothing_is_written(mem):
    pack = tiny_pack({"A": []})
    load_pack(mem, pack)
    rows = [{"student_code": "S1", "question_id": "A1", "label": "A"},
            {"student_code": "S1", "question_id": "A2", "label": "Z"}]
    with pytest.raises(AnswerError) as e:
        load_answers(mem, rows)
    assert "A2" in str(e.value)
    assert count(mem, "MATCH (s:Student) RETURN count(s) AS n") == 0


@pytest.mark.parametrize("code", ["Budi Santoso", "", "x" * 40, "ani@sekolah"])
def test_student_codes_must_look_like_codes(mem, code):
    load_pack(mem, tiny_pack({"A": []}))
    with pytest.raises(AnswerError):
        load_answers(mem, [{"student_code": code, "question_id": "A1", "label": "A"}])


def test_answers_in_two_sessions_are_kept_apart(mem):
    pack = tiny_pack({"A": []})
    load_pack(mem, pack)
    load_answers(mem, all_right(pack, "S1"), session="mon")
    load_answers(mem, all_right(pack, "S1"), session="fri")
    assert count(mem, "MATCH (:Student)-[c:CHOSE]->() RETURN count(c) AS n") == 6
