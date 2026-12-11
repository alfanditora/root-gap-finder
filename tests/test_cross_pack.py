"""Cross-pack prerequisites (item 7): a small percent and ratio pack that needs fraction and decimal skills."""
import os

import pytest

from conftest import DECIMALS, FRACTIONS, ROOT
from helpers import answers_for
from rootgap import db as rdb
from rootgap.check import check_db, check_pack, check_pack_folder
from rootgap.cli import main
from rootgap.diagnose import Diagnoser
from rootgap.pack import PackError, load_answers, load_pack, read_pack

PERCENT = os.path.join(ROOT, "packs", "percent")


@pytest.fixture
def three(mem):
    for p in (FRACTIONS, DECIMALS, PERCENT):
        load_pack(mem, read_pack(p))
    return mem


def everything_right(db, code, wrong):
    """Answer every question in the store correctly, except `wrong` {question_id: label}."""
    rows = rdb.run(db, "MATCH (q:Question)-[:HAS_OPTION]->(o:Option {correct:true}) RETURN q.id AS q, o.label AS l")
    return answers_for(code, {r["q"]: wrong.get(r["q"], r["l"]) for r in rows})


def test_percent_pack_is_small_and_needs_fraction_and_decimal_skills():
    pack = read_pack(PERCENT)
    assert 3 <= len(pack.skills) <= 5 and pack.depends_on == ["fractions", "decimals"]
    outside = {r["requires_id"] for r in pack.requires} - {s["id"] for s in pack.skills}
    assert any(s.startswith("F") for s in outside) and any(s.startswith("D") for s in outside)
    assert all(sum(q["skill_id"] == s["id"] for q in pack.questions) >= 3 for s in pack.skills)


def test_the_folder_check_resolves_links_to_the_earlier_packs():
    assert check_pack_folder(PERCENT) == []
    alone = check_pack(read_pack(PERCENT))                 # without the earlier packs the links dangle
    assert {p.kind for p in alone} == {"dangling"}


def test_a_broken_cross_pack_link_is_caught(tmp_path):
    pack = read_pack(PERCENT)
    pack.requires.append({"skill_id": "P01", "requires_id": "F99"})
    pack.misconceptions[0]["hinders_skill_id"] = "D77"
    external = {s["id"] for p in (FRACTIONS, DECIMALS) for s in read_pack(p).skills}
    bad = check_pack(pack, external=external)
    assert {i for p in bad for i in p.ids} == {"F99", "D77"} and all(p.kind == "dangling" for p in bad)


def test_loading_before_the_earlier_packs_is_refused(mem):
    with pytest.raises(PackError) as e:
        load_pack(mem, read_pack(PERCENT))
    assert "F04" in str(e.value) and "fractions" in str(e.value)


def test_the_three_packs_load_together_and_pass_the_check(three):
    assert check_db(three) == []
    assert rdb.run(three, "MATCH (:Skill {id:'P01'})-[:REQUIRES]->(s:Skill) RETURN collect(s.id) AS ids")[0]["ids"]
    load_pack(three, read_pack(FRACTIONS))                 # reloading an earlier pack keeps the links into it
    n = rdb.run(three, "MATCH (:Skill {id:'P01'})-[:REQUIRES]->(:Skill {id:'F04'}) RETURN count(*) AS n")[0]["n"]
    assert n == 1


def test_a_root_is_found_in_an_earlier_pack(three):
    p01 = [q["id"] for q in read_pack(PERCENT).questions if q["skill_id"] == "P01"]
    opts = {(o["question_id"], o["misconception_id"]): o["label"] for o in read_pack(PERCENT).options}
    wrong = {q: opts[(q, "MP02")] for q in p01 if (q, "MP02") in opts}   # misconception hindering decimals D02
    assert len(wrong) == 3
    wrong.update({"D02Q1": "B", "D02Q2": "B"})            # and wrong on D02 itself
    load_answers(three, everything_right(three, "X1", wrong))
    d = Diagnoser(three).diagnose("X1")
    assert d.likely_roots == ["D02"]
    [f] = [f for f in d.findings if f.root == "D02"]
    assert any(e.path == ["P01", "D02"] for e in f.evidence)


def test_percent_of_an_amount_can_trace_back_to_the_fraction_pack(three):
    wrong = {q["id"]: "B" for q in read_pack(PERCENT).questions if q["skill_id"] == "P02"}
    wrong.update({"F12Q1": "B", "F12Q2": "B", "F12Q3": "B"})
    load_answers(three, everything_right(three, "X2", wrong))
    d = Diagnoser(three).diagnose("X2")
    assert d.likely_roots == ["F12"]
    assert any(e.path == ["P02", "F12"] for f in d.findings for e in f.evidence)


def test_cli_check_and_load_order(tmp_path, capsys):
    assert main(["check", "--pack", PERCENT]) == 0
    store = str(tmp_path / "p.rl")
    assert main(["load", PERCENT, "--db", store]) == 1
    assert "fractions" in capsys.readouterr().err
    for p in (FRACTIONS, DECIMALS, PERCENT):
        assert main(["load", p, "--db", store]) == 0
    assert main(["check", "--db", store]) == 0
