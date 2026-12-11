"""The shipped store has a made-up retest for class 11A: some roots cleared, some remaining, one new (final QA, item 2)."""
import os
import re

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.retest import compare
from rootgap.web import App

SHIPPED = os.path.join(ROOT, "data", "classes.rl")
CSV = os.path.join(ROOT, "examples", "classes", "retest_11A.csv")


@pytest.fixture(scope="module")
def store():
    d = rdb.open_db(SHIPPED, read_only=True)
    yield d
    d.close()


def test_retest_csv_is_codes_only_and_labelled_demo():
    with open(CSV, encoding="utf-8") as f:
        head = f.readline().strip()
        codes = {line.split(",")[0] for line in f}
    assert head == "student_code,question_id,label,class_name"
    assert codes and all(re.fullmatch(r"11A\d\d", c) for c in codes)
    with open(os.path.join(ROOT, "examples", "classes", "README.md"), encoding="utf-8") as f:
        assert "retest_11A.csv" in f.read()


def test_shipped_store_has_cleared_remaining_and_one_new(store):
    changes = compare(store, "default", "retest", "11A")
    assert any(c.cleared for c in changes)
    assert any(c.remaining for c in changes)
    assert sum(1 for c in changes if c.new) == 1


def test_retest_page_shows_all_three_columns_filled(store):
    page = App(store, store_name=SHIPPED).handle("GET", "/retest", {"after": ["retest"], "class": ["11A"]}, {}, {}).body.decode("utf-8")
    rows = re.findall(r"<tr><td>(.*?)</tr>", page)
    cells = [re.findall(r"<td>(.*?)</td>", "<td>" + r) for r in rows]
    for col in (1, 2, 3):                       # Cleared, Remaining, New
        assert any(c[col] != "-" for c in cells), col
    main = page.split("<main")[1].split("</main>")[0]
    assert "Demo data: made-up retest answers" in main


def test_own_store_gets_no_demo_label(store):
    page = App(store, store_name="my_school.rl").handle("GET", "/retest", {"after": ["retest"], "class": ["11A"]},
                                                         {}, {}).body.decode("utf-8")
    assert "Demo data" not in page
