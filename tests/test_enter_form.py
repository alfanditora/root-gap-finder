"""Enter answers page: class name field and pack checkboxes (final QA round, item 3). Uses a COPY of the shipped store."""
import os
import shutil

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.groups import class_codes
from rootgap.web import App


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    copy = tmp_path_factory.mktemp("store") / "classes.rl"
    shutil.copy(os.path.join(ROOT, "data", "classes.rl"), copy)
    d = rdb.open_db(str(copy))
    yield App(d)
    d.close()


def get(app, query=None):
    return app.handle("GET", "/enter", query or {}, {}, {}).body.decode("utf-8")


def test_default_shows_one_pack_with_checkboxes_and_select_all(app):
    html = get(app)
    assert html.count('type="checkbox" name="pack"') == 6
    assert html.count("checked") == 1 and 'value="fractions" checked' in html
    assert 'name="q_F01Q1"' in html and 'name="q_A01Q1"' not in html
    assert html.count('type="radio"') == 36 * 4
    assert 'href="/enter?pack=all"' in html and "Select all packs" in html


def test_class_and_student_fields_use_11a_placeholders(app):
    html = get(app)
    assert 'name="class_name"' in html and 'placeholder="11A"' in html
    assert 'placeholder="11A02"' in html


def test_picking_packs_and_all(app):
    html = get(app, {"pack": ["algebra", "trig"]})
    assert 'name="q_A01Q1"' in html and 'name="q_T01Q1"' in html and 'name="q_F01Q1"' not in html
    assert 'value="algebra" checked' in html and 'value="trig" checked' in html
    html = get(app, {"pack": ["all"]})
    assert html.count('type="radio"') == 131 * 4
    assert get(app, {"pack": ["nope"]}).count('type="radio"') == 36 * 4      # unknown pack: back to the default


def test_submit_with_class_name_puts_the_student_in_the_class(app):
    r = app.handle("POST", "/enter", {}, {"student": ["11A90"], "class_name": ["11A"], "q_A05Q1": ["A"]}, {})
    assert r.status == 303 and r.headers["Location"] == "/student/11A90"
    assert "11A90" in class_codes(app.db, "11A")
    r = app.handle("POST", "/enter", {}, {"student": ["11A91"], "class_name": ["Class 11 A!"], "q_A05Q1": ["A"]}, {})
    assert r.status == 400
