"""Plan page and class view: shared groups first, one-student groups folded under "Individual follow-up" (item 8)."""
import os

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.plan import build_plan
from rootgap.web import App


@pytest.fixture(scope="module")
def app():
    d = rdb.open_db(os.path.join(ROOT, "data", "classes.rl"), read_only=True)
    yield App(d)
    d.close()


def get(app, path, query=None):
    return app.handle("GET", path, query or {}, {}, {}).body.decode("utf-8")


def singles(app):
    p = build_plan(app.db, "11A")
    one = [g for g in p.groups if len(g.students) == 1]
    return one, len({c for g in one for c in g.students})


@pytest.mark.parametrize("path,marker", [("/plan", 'id="g-'), ("/", 'class="card likely"')])
def test_single_student_groups_are_folded_after_the_shared_ones(app, path, marker):
    one, n = singles(app)
    assert one and n
    html = get(app, path, {"class": ["11A"]})
    summary = f"Individual follow-up ({n} student{'s' if n != 1 else ''})"
    assert summary in html
    before, _, after = html.partition(f'<details class="individual"><summary>{summary}</summary>')
    assert after, "folded block missing"
    folded = after.split("</details>")[0] if path == "/" else after
    for g in one:
        assert g.skill_id in folded
    shared = build_plan(app.db, "11A").groups[0]
    assert len(shared.students) > 1 and f"({shared.skill_id})" in before
    assert '<details class="individual" open' not in html
