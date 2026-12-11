"""A second pack must work with no code change: that is the reuse claim."""
import os

import pytest

from conftest import DECIMALS, FRACTIONS, ROOT
from helpers import answers_for
from rootgap.check import check_db, check_pack
from rootgap.cli import main
from rootgap.diagnose import Diagnoser
from rootgap.pack import load_answers, load_pack, read_pack
from rootgap.search import search


def right_label(pack):
    return {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}


@pytest.fixture
def both(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_pack(mem, read_pack(DECIMALS))
    return mem


def test_second_pack_loads_and_passes_the_check(mem):
    pack = read_pack(DECIMALS)
    assert check_pack(pack) == []
    load_pack(mem, pack)
    assert check_db(mem) == []
    assert len(pack.skills) >= 4 and all(s["id"].startswith("D") for s in pack.skills)


def test_second_pack_ids_do_not_clash_with_fractions():
    f, d = read_pack(FRACTIONS), read_pack(DECIMALS)
    for field in ("skills", "questions", "options", "misconceptions"):
        assert not ({r["id"] for r in getattr(f, field)} & {r["id"] for r in getattr(d, field)}), field


def test_second_pack_diagnoses_a_root_gap(mem):
    pack = read_pack(DECIMALS)
    load_pack(mem, pack)
    right = right_label(pack)
    picks = {q: right[q] for q in right}
    picks.update({"D03Q1": "B", "D03Q2": "B", "D05Q1": "B", "D05Q2": "B"})     # compare gap, and rounding which needs it
    load_answers(mem, answers_for("D1", picks))
    d = Diagnoser(mem).diagnose("D1")
    assert [(f.root, f.result) for f in d.findings] == [("D03", "likely")]
    assert any(e.path == ["D05", "D03"] for e in d.findings[0].evidence)


def test_both_packs_live_in_one_store_without_mixing(both):
    d = Diagnoser(both)
    assert {"F01", "D01"} <= set(d.names)
    assert d.prereqs["D02"] == ["D01"] and d.prereqs["F02"] == ["F01"]


def test_search_finds_decimal_skills_in_a_shared_store(both):
    assert search(both, "which is bigger, 0.25 or 0.4?").suggestions[0].skill_id == "D03"
    assert search(both, "round 3.6 to the nearest whole number").suggestions[0].skill_id == "D05"
    assert search(both, "2.4 + 1.35").suggestions[0].skill_id == "D04"
    assert search(both, "1/2 + 1/3").suggestions[0].skill_id == "F10"


def test_load_through_the_command_line(tmp_path, capsys):
    path = str(tmp_path / "d.rl")
    assert main(["load", DECIMALS, "--db", path]) == 0
    assert main(["check", "--db", path]) == 0
    assert "OK" in capsys.readouterr().out


def test_pack_guide_names_every_file_and_column():
    text = open(os.path.join(ROOT, "docs", "PACK_GUIDE.md"), encoding="utf-8").read()
    for name in ("skills.csv", "requires.csv", "misconceptions.csv", "questions.csv", "options.csv", "answers.csv"):
        assert name in text
    for col in ("name_en", "name_id", "keywords", "requires_id", "hinders_skill_id", "is_correct", "misconception_id",
                "student_code"):
        assert col in text
    assert "rootgap check" in text and "CC BY" in text
