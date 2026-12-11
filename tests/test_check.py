from helpers import tiny_pack
from conftest import FRACTIONS
from rootgap.check import check_db, check_pack
from rootgap.pack import load_pack, read_pack


def kinds(problems):
    return sorted({p.kind for p in problems})


def test_fraction_pack_is_clean(mem):
    pack = read_pack(FRACTIONS)
    assert check_pack(pack) == []
    load_pack(mem, pack)
    assert check_db(mem) == []


def test_loop_is_reported(mem):
    pack = tiny_pack({"A": ["B"], "B": ["A"], "C": []})
    load_pack(mem, pack)
    problems = [p for p in check_db(mem) if p.kind == "loop"]
    assert sorted(i for p in problems for i in p.ids) == ["A", "B"]


def test_skill_with_no_question_is_reported(mem):
    pack = tiny_pack({"A": []})
    pack.skills.append({"id": "B", "name_en": "B", "name_id": "B", "keywords": ""})
    load_pack(mem, pack)
    problems = check_db(mem)
    assert [p.ids for p in problems if p.kind == "no_question"] == [["B"]]


def test_question_needs_exactly_one_correct_option(mem):
    pack = tiny_pack({"A": []})
    for o in pack.options:
        if o["id"] == "A1B":
            o["is_correct"] = True          # A1 now has two correct
        if o["id"] == "A2A":
            o["is_correct"] = False         # A2 now has none
    load_pack(mem, pack)
    problems = [p for p in check_db(mem) if p.kind == "correct_count"]
    assert sorted(i for p in problems for i in p.ids) == ["A1", "A2"]


def test_check_pack_finds_dangling_and_duplicate_ids():
    pack = tiny_pack({"A": [], "B": ["A"]})
    pack.requires.append({"skill_id": "B", "requires_id": "ZZ"})
    pack.questions.append({"id": "B1", "skill_id": "B", "text": "again"})
    pack.questions.append({"id": "Q9", "skill_id": "NOPE", "text": "x"})
    pack.options.append({"id": "Q9A", "question_id": "Q404", "label": "A", "text": "x",
                         "is_correct": True, "misconception_id": ""})
    pack.options.append({"id": "B1Z", "question_id": "B1", "label": "Z", "text": "x",
                         "is_correct": False, "misconception_id": "mNONE"})
    pack.misconceptions.append({"id": "mQ", "hinders_skill_id": "NOSKILL", "description": "d"})
    ks = kinds(check_pack(pack))
    assert "dangling" in ks and "duplicate" in ks
    ids = {i for p in check_pack(pack) for i in p.ids}
    assert {"ZZ", "B1", "NOPE", "Q404", "mNONE", "NOSKILL"} <= ids
