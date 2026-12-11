"""Three made-up classes (5A, 5B, 6A) with planted profiles (item 3). Made-up data: no claim about real prevalence."""
import csv
import os
import re

import pytest

from conftest import FRACTIONS, ROOT
from rootgap import db as rdb
from rootgap.diagnose import LIKELY, Diagnoser
from rootgap.pack import load_answers, load_pack, read_pack
from rootgap.synth import CLASSES, DEFAULT_SEED, generate_classes

CLASS_DIR = os.path.join(ROOT, "examples", "classes")


@pytest.fixture(scope="module")
def made():
    return generate_classes(read_pack(FRACTIONS), DEFAULT_SEED)


@pytest.fixture
def classes_db(mem, made):
    rows, _ = made
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, rows)
    return mem


def test_same_seed_gives_the_same_data_and_another_seed_does_not():
    pack = read_pack(FRACTIONS)
    assert generate_classes(pack, 7) == generate_classes(pack, 7)
    assert generate_classes(pack, 7)[0] != generate_classes(pack, 8)[0]


def test_three_classes_of_24_to_32_students_with_codes_only(made):
    rows, profiles = made
    assert CLASSES == ("5A", "5B", "6A")
    for c in CLASSES:
        n = len({p["student_code"] for p in profiles if p["class_name"] == c})
        assert 24 <= n <= 32, (c, n)
    assert all(re.fullmatch(r"[56][AB]\d{2}", r["student_code"]) for r in rows)
    assert {r["class_name"] for r in rows} == set(CLASSES)


def test_every_planted_profile_is_present(made):
    kinds = {p["profile"] for p in made[1]}
    assert {"one_root", "two_roots", "slip_prone", "guesser", "missing", "no_gap"} <= kinds


def test_the_committed_csv_files_match_the_generator(made):
    rows, profiles = made
    with open(os.path.join(CLASS_DIR, "answers.csv"), encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == [{k: str(v) for k, v in r.items()} for r in rows]
    with open(os.path.join(CLASS_DIR, "profiles.csv"), encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == [{k: str(v) for k, v in p.items()} for p in profiles]


def test_same_score_different_gap_pairs(classes_db, made):
    dg = Diagnoser(classes_db)
    pairs = {}
    for p in made[1]:
        if p["pair"]:
            pairs.setdefault(p["pair"], []).append(p)
    assert len(pairs) >= 3
    for name, (a, b) in pairs.items():
        da, db_ = dg.diagnose(a["student_code"]), dg.diagnose(b["student_code"])
        assert da.score == db_.score and da.answered == db_.answered, name
        assert da.likely_roots and db_.likely_roots, name
        assert set(da.likely_roots) != set(db_.likely_roots), name
        assert da.likely_roots == a["planted_roots"].split() and db_.likely_roots == b["planted_roots"].split()


def test_planted_one_and_two_roots_are_found(classes_db, made):
    dg = Diagnoser(classes_db)
    for p in made[1]:
        if p["profile"] in ("one_root", "two_roots"):
            assert dg.diagnose(p["student_code"]).likely_roots == sorted(p["planted_roots"].split()), p


def test_missing_answers_give_not_sure_yet_never_a_guess(classes_db, made):
    dg = Diagnoser(classes_db)
    missing = [p for p in made[1] if p["profile"] == "missing"]
    assert len(missing) >= 3
    for p in missing:
        d = dg.diagnose(p["student_code"])
        assert d.answered < 36
        assert d.likely_roots == [], p
        assert d.findings and all(f.result != LIKELY for f in d.findings)


def test_students_are_linked_to_their_class(classes_db, made):
    for c in CLASSES:
        want = len({p["student_code"] for p in made[1] if p["class_name"] == c})
        got = rdb.run(classes_db, "MATCH (s:Student)-[:IN_CLASS]->(:Class {name:$c}) RETURN count(s) AS n", {"c": c})
        assert got[0]["n"] == want


def test_readme_for_the_classes_says_made_up():
    text = open(os.path.join(CLASS_DIR, "README.md"), encoding="utf-8").read().lower()
    assert "made up" in text and "no claim" in text and "prevalence" in text


def test_the_committed_retest_file_matches_the_generator(made):
    from rootgap.synth import generate_retest
    rows = generate_retest(read_pack(FRACTIONS), made[1], "6A", DEFAULT_SEED)
    with open(os.path.join(CLASS_DIR, "retest_6A.csv"), encoding="utf-8") as f:
        assert list(csv.DictReader(f)) == [{k: str(v) for k, v in r.items()} for r in rows]
    assert {r["student_code"][:2] for r in rows} == {"6A"}
