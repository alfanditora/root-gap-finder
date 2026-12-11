"""Algebra, trigonometry and complex-number packs (author-written, not teacher-reviewed)."""
import os

import pytest

from conftest import ROOT
from helpers import tiny_pack
from rootgap import db as rdb
from rootgap.check import check_db, check_pack, check_pack_folder
from rootgap.diagnose import LIKELY, Diagnoser
from rootgap.pack import load_answers, load_pack, read_pack

PACKS = os.path.join(ROOT, "packs")
ORDER = ["fractions", "decimals", "percent", "algebra", "trig", "complex"]
NEW = {"algebra": (10, "A"), "trig": (8, "T"), "complex": (6, "C")}


def pack(name):
    return read_pack(os.path.join(PACKS, name))


@pytest.mark.parametrize("name", sorted(NEW))
def test_new_pack_shape(name):
    n_skills, prefix = NEW[name]
    p = pack(name)
    assert len(p.skills) == n_skills and all(s["id"].startswith(prefix) for s in p.skills)
    for s in p.skills:
        qs = [q for q in p.questions if q["skill_id"] == s["id"]]
        assert len(qs) == 3, s["id"]
        for q in qs:
            opts = [o for o in p.options if o["question_id"] == q["id"]]
            assert len(opts) == 4 and sum(o["is_correct"] for o in opts) == 1, q["id"]
            assert all(o["misconception_id"] for o in opts if not o["is_correct"]), q["id"]   # every wrong option named
            assert len({o["text"] for o in opts}) == 4, q["id"]                                # no repeated option
            assert len({o["label"] for o in opts if o["is_correct"]} | {"A", "B", "C", "D"}) == 4


@pytest.mark.parametrize("name", sorted(NEW))
def test_new_pack_passes_the_checker_with_its_cross_pack_links(name):
    assert check_pack_folder(os.path.join(PACKS, name)) == []
    p = pack(name)
    own = {s["id"] for s in p.skills}
    assert any(r["requires_id"] not in own for r in p.requires), "needs a cross-pack prerequisite"
    for s in p.skills:
        assert s["anchor_framework"] == "CCSS Math" and s["anchor_status"] == "verified", s["id"]
    for m in p.misconceptions:
        assert m["evidence_status"] in ("", "unverified"), m["id"]      # nothing new is claimed as checked


def test_cross_pack_prerequisites_are_the_ones_we_meant():
    req = {(r["skill_id"], r["requires_id"]) for name in NEW for r in pack(name).requires}
    assert {("A06", "F10"), ("A05", "F03"), ("A08", "F06")} <= req                # algebra back to fractions
    assert {("T04", "A05"), ("T05", "F06"), ("T02", "P04")} <= req                # trig back to algebra, fractions, ratio
    assert {("C04", "T01"), ("C06", "T06"), ("C05", "A10")} <= req                # complex back to trig and algebra
    assert {"fractions"} <= set(pack("algebra").depends_on)
    assert {"fractions", "percent", "algebra"} <= set(pack("trig").depends_on)
    assert {"algebra", "trig"} <= set(pack("complex").depends_on)


def test_a_misconception_from_another_pack_must_be_declared():
    p = tiny_pack({"B": []})
    p.options[1]["misconception_id"] = "M01"                       # lives in another pack
    assert [x.kind for x in check_pack(p)] == ["dangling"]
    assert check_pack(p, external_misconceptions={"M01"}) == []


def test_checker_refuses_an_unknown_misconception_in_a_pack_folder(tmp_path):
    import shutil
    for name in ("fractions", "algebra"):
        shutil.copytree(os.path.join(PACKS, name), tmp_path / name)
    opts = (tmp_path / "algebra" / "options.csv").read_text(encoding="utf-8")
    (tmp_path / "algebra" / "options.csv").write_text(opts.replace(",M25\n", ",MXX\n", 1), encoding="utf-8")
    assert [x.kind for x in check_pack_folder(str(tmp_path / "algebra"))] == ["dangling"]


@pytest.fixture
def all_packs(mem):
    for name in ORDER:
        load_pack(mem, pack(name))
    return mem


def test_all_six_packs_load_together_without_loops(all_packs):
    assert [p for p in check_db(all_packs) if p.kind in ("loop", "correct_count")] == []
    n = rdb.run(all_packs, "MATCH (s:Skill) RETURN count(s) AS n")[0]["n"]
    assert n == 12 + 5 + 4 + 10 + 8 + 6


def test_a_fraction_gap_is_found_behind_a_trig_error(all_packs):
    """Wrong on T04 (solving a right triangle), on A05 (two-step equations) and on F03: root F03, path T04 > A05 > F03."""
    rows = []
    for name in ORDER:
        x = pack(name)
        for q in x.questions:
            opts = [o for o in x.options if o["question_id"] == q["id"]]
            pick = next(o for o in opts if o["is_correct"] != (q["skill_id"] in ("T04", "A05", "F03")))
            rows.append({"student_code": "G1", "question_id": q["id"], "label": pick["label"]})
    load_answers(all_packs, rows)
    d = Diagnoser(all_packs).diagnose("G1")
    assert d.likely_roots == ["F03"]
    [f] = [f for f in d.findings if f.result == LIKELY]
    paths = {" > ".join(e.path) for e in f.evidence}
    assert any(path.startswith("T04 > A05") and path.endswith("F03") for path in paths), paths
