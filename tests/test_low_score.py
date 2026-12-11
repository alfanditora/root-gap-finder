"""Very low overall score (below 40% right): a check-by-hand note, and long evidence lists folded (final QA, item 5)."""
import os
import re

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.diagnose import Diagnosis
from rootgap.plan import build_plan
from rootgap.report import LOW_NOTE
from rootgap.web import App

NOTE = "Very low overall score: check by hand before reteaching"


@pytest.fixture(scope="module")
def app():
    d = rdb.open_db(os.path.join(ROOT, "data", "classes.rl"), read_only=True)
    yield App(d)
    d.close()


def get(app, path, query=None):
    return app.handle("GET", path, query or {}, {}, {}).body.decode("utf-8")


def test_threshold_is_below_40_percent():
    assert LOW_NOTE == NOTE
    assert Diagnosis("x", "findings", answered=10, score=3).very_low
    assert not Diagnosis("x", "findings", answered=10, score=4).very_low
    assert not Diagnosis("x", "no_answers").very_low


def test_low_student_page_has_note_and_folds_evidence(app):
    html = get(app, "/student/11A23")                 # 31 of 131 right
    assert NOTE in html
    cards = html.split('<div class="card ')[1:]
    folded = [c for c in cards if "Show all" in c]
    assert folded
    for c in folded:
        n = int(re.search(r"Show all (\d+) rows", c).group(1))
        head, _, rest = c.partition("<details")
        rest = rest.split("</details>")[0]
        assert head.count("<tr><td>") == 10 and rest.count("<tr><td>") == n - 10


def test_normal_student_page_has_no_note(app):
    html = get(app, "/student/11A01")
    assert NOTE not in html


def test_short_evidence_is_not_folded(app):
    html = get(app, "/student/11A01")
    assert "Show all" not in html or all(
        int(n) > 10 for n in re.findall(r"Show all (\d+) rows", html))


def test_plan_and_class_view_carry_the_note(app):
    p = build_plan(app.db, "11A")
    assert p.very_low == ["11A23", "11A26"]
    for path in ("/plan", "/"):
        html = get(app, path, {"class": ["11A"]})
        assert NOTE in html and "11A23" in html.split(NOTE, 1)[1][:400]
