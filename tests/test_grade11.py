"""Made-up Grade 11 class (11A) over all six packs, with cross-pack planted gaps. No claim about real prevalence."""
import csv
import os

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.diagnose import LIKELY, Diagnoser
from rootgap.pack import PACK_ORDER, load_all_packs, load_answers, read_all_packs
from rootgap.plan import build_plan, plan_html
from rootgap.synth import G11_CLASS, G11_CROSS, G11_PAIRS, G11_SIZE, generate_grade11

CLASS_DIR = os.path.join(ROOT, "examples", "classes")


@pytest.fixture(scope="module")
def merged():
    return read_all_packs(os.path.join(ROOT, "packs"))


@pytest.fixture(scope="module")
def made(merged):
    return generate_grade11(merged)


@pytest.fixture
def g11(mem, made):
    load_all_packs(mem, os.path.join(ROOT, "packs"))
    load_answers(mem, made[0])
    return mem


def test_pack_order_and_merge(merged):
    assert PACK_ORDER == ("fractions", "decimals", "percent", "algebra", "trig", "complex")
    assert len(merged.skills) == 45 and len(merged.questions) == 131


def test_class_shape_and_determinism(merged, made):
    rows, profiles = made
    assert G11_CLASS == "11A" and len(profiles) == G11_SIZE == 28
    assert generate_grade11(merged) == made and generate_grade11(merged, seed=1)[0] != rows
    assert {r["class_name"] for r in rows} == {"11A"}
    assert all(p["student_code"].startswith("11A") for p in profiles)
    kinds = {p["profile"] for p in profiles}
    assert {"pair", "cross_pack", "one_root", "two_roots", "slip_prone", "guesser", "missing", "no_gap"} <= kinds


def test_the_committed_csv_files_match_the_generator(made):
    rows, profiles = made
    with open(os.path.join(CLASS_DIR, "grade11_answers.csv"), encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == [{k: str(v) for k, v in r.items()} for r in rows]
    with open(os.path.join(CLASS_DIR, "grade11_profiles.csv"), encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == [{k: str(v) for k, v in p.items()} for p in profiles]


def score(rows, code, right):
    return sum(1 for r in rows if r["student_code"] == code and right[r["question_id"]] == r["label"])


def test_three_same_score_different_gap_pairs(g11, made, merged):
    rows, profiles = made
    right = {o["question_id"]: o["label"] for o in merged.options if o["is_correct"]}
    dg = Diagnoser(g11)
    assert len(G11_PAIRS) == 3
    for name, *_ in G11_PAIRS:
        a, b = [p for p in profiles if p["pair"] == name]
        assert score(rows, a["student_code"], right) == score(rows, b["student_code"], right), name
        assert a["planted_roots"] != b["planted_roots"]
        for p in (a, b):
            assert dg.diagnose(p["student_code"]).likely_roots == [p["planted_roots"]], p


def test_cross_pack_students_are_traced_back_to_the_earlier_pack(g11, made):
    _, profiles = made
    dg = Diagnoser(g11)
    cross = [p for p in profiles if p["profile"] == "cross_pack"]
    assert len(cross) == len(G11_CROSS) >= 2
    for p in cross:
        d = dg.diagnose(p["student_code"])
        assert d.likely_roots == [p["planted_roots"]], p
        [f] = [f for f in d.findings if f.result == LIKELY]
        paths = [e.path for e in f.evidence]
        packs = lambda path: {sid[0] for sid in path}
        assert any(len(packs(path)) >= 2 for path in paths), (p, paths)        # the path crosses packs
    assert any(p["planted_roots"].startswith("F") for p in cross)              # a fraction gap behind trig/algebra


def test_plan_for_11A_shows_a_three_pack_evidence_path_and_ccss_codes(g11):
    plan = build_plan(g11, "11A")
    assert plan.groups
    paths = [path for g in plan.groups for path in g.evidence_paths]
    assert any(path.startswith("T") and path.endswith("F03") and " > A" in path for path in paths), paths
    html = plan_html(plan)
    assert "Class 11A" in html and "CCSS Math" in html


def test_the_shipped_classes_store_has_11A_and_all_packs():
    db = rdb.open_db(os.path.join(ROOT, "data", "classes.rl"), read_only=True)
    try:
        n = rdb.run(db, "MATCH (s:Student)-[:IN_CLASS]->(:Class {name:'11A'}) RETURN count(s) AS n")[0]["n"]
        skills = rdb.run(db, "MATCH (s:Skill) RETURN count(s) AS n")[0]["n"]
    finally:
        db.close()
    assert n == 28 and skills == 45
