"""Teacher words in the skill keywords and equation-shaped questions (final QA round, item 4)."""
import csv
import os

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.pack import load_pack, read_pack
from rootgap.search import normalize, search

PACKS = ["fractions", "decimals", "percent", "algebra", "trig", "complex"]


@pytest.fixture(scope="module")
def all_packs():
    d = rdb.open_db(":memory:")
    for name in PACKS:
        load_pack(d, read_pack(os.path.join(ROOT, "packs", name)))
    yield d
    d.close()


def ids(db, text):
    return [s.skill_id for s in search(db, text).suggestions]


def test_every_skill_has_teacher_keywords():
    for name in PACKS:
        with open(os.path.join(ROOT, "packs", name, "skills.csv"), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                assert len(row["keywords"].split()) >= 3, row["id"]


@pytest.mark.parametrize("text", ["x + 5 = 12", "Solve 3x - 4 = 11"])
def test_one_variable_equations_suggest_a05(all_packs, text):
    assert ids(all_packs, text)[0] == "A05"


def test_variables_on_both_sides_suggest_a06(all_packs):
    assert ids(all_packs, "5x + 2 = 3x + 10")[0] == "A06"


def test_sin_30_degrees_suggests_the_right_triangle_skills(all_packs):
    got = ids(all_packs, "sin 30 degrees")
    assert "T03" in got and "T04" in got


@pytest.mark.parametrize("text,skill", [("slope of a line", "A08"), ("discount on a price", "P02"),
                                        ("hypotenuse of a triangle", "T01")])
def test_teacher_words_find_the_skill(all_packs, text, skill):
    assert skill in ids(all_packs, text)


def test_equation_words_never_leak_signs():
    for w in normalize("Solve 3x - 4 = 11").words + normalize("x + 5 = 12").words:
        assert w.isalpha()
