"""Final QA, item 7: no repeated curriculum code in a path; the map page has the normal page width."""
import os
import re

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.report import anchor_path
from rootgap.web import App


def test_repeated_anchor_shows_once():
    a = {"P02": "CCSS Math 6.RP.3c", "P01": "CCSS Math 6.RP.3c", "D02": "CCSS Math 5.NBT.1"}
    assert anchor_path(["P02", "P01"], a) == "CCSS Math 6.RP.3c"
    assert anchor_path(["P02", "P01", "D02"], a) == "CCSS Math 6.RP.3c > CCSS Math 5.NBT.1"
    assert anchor_path(["P02", "X", "P01"], a) == "CCSS Math 6.RP.3c > no anchor > CCSS Math 6.RP.3c"


@pytest.fixture(scope="module")
def app():
    d = rdb.open_db(os.path.join(ROOT, "data", "classes.rl"), read_only=True)
    yield App(d)
    d.close()


def test_map_page_uses_the_same_width_as_other_pages(app):
    def main_tag(path, q):
        html = app.handle("GET", path, q, {}, {}).body.decode("utf-8")
        return re.search(r"<main[^>]*>", html).group(0), html
    plan_main, _ = main_tag("/plan", {"class": ["11A"]})
    map_main, html = main_tag("/map", {"class": ["11A"]})
    assert map_main == plan_main and "wide" not in html.split("<main")[1].split(">")[0]
    assert '<div class="mapbox">' in html


def test_no_page_repeats_a_code_in_a_curriculum_path(app):
    for code in ("11A01", "11A23", "6A15"):
        html = app.handle("GET", f"/student/{code}", {}, {}, {}).body.decode("utf-8")
        for path in re.findall(r"Curriculum: ([^<]*)", html):
            parts = path.split(" &gt; ")
            assert all(a != b for a, b in zip(parts, parts[1:])), path
