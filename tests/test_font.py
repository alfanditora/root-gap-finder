"""Inter, bundled locally (SIL Open Font License 1.1): files, licence, @font-face, serving, and no outside URLs."""
import os
import re

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap import plan as plan_mod
from rootgap.web import CSP, CSS, FONT_FILES, FONT_STACK, MONO_STACK, App

FONTS = os.path.join(ROOT, "rootgap", "static", "fonts")
WOFF2 = "inter-latin-wght-normal.woff2"
SHIPPED = os.path.join(ROOT, "data", "classes.rl")
REPO = "https://github.com/alfanditora/root-gap-finder"


@pytest.fixture(scope="module")
def app():
    d = rdb.open_db(SHIPPED, read_only=True)
    yield App(d, store_name="data/classes.rl")
    d.close()


def test_font_file_and_licence_are_in_the_repo():
    with open(os.path.join(FONTS, WOFF2), "rb") as f:
        assert f.read(4) == b"wOF2"
    with open(os.path.join(FONTS, "LICENSE"), encoding="utf-8") as f:
        text = f.read()
    assert "SIL OPEN FONT LICENSE Version 1.1" in text and "The Inter Project Authors" in text
    assert set(FONT_FILES) == {WOFF2}


def test_font_face_rules_point_to_the_bundled_file():
    faces = re.findall(r"@font-face\{([^}]*)\}", CSS.replace(" ", "").replace("\n", ""))
    assert faces
    for face in faces:
        assert "font-family:Inter" in face and "font-display:swap" in face
        for url in re.findall(r"url\(([^)]*)\)", face):
            name = url.strip("'\"").rsplit("/", 1)[-1]
            assert url.strip("'\"") == f"/static/fonts/{name}" and os.path.isfile(os.path.join(FONTS, name))
    assert FONT_STACK == 'Inter, system-ui, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
    assert MONO_STACK == 'ui-monospace, "Cascadia Mono", Consolas, monospace'
    assert f"font-family:{FONT_STACK}" in CSS and f"font-family:{MONO_STACK}" in CSS
    assert FONT_STACK in plan_mod.PRINT_CSS


def test_server_sends_the_font_with_the_right_type(app):
    r = app.handle("GET", f"/static/fonts/{WOFF2}", {}, {}, {})
    assert r.status == 200 and r.headers["Content-Type"] == "font/woff2"
    with open(os.path.join(FONTS, WOFF2), "rb") as f:
        assert r.body == f.read()
    for bad in ("/static/fonts/LICENSE.woff2", "/static/fonts/../web.py", "/static/fonts/", "/static/x.woff2"):
        assert app.handle("GET", bad, {}, {}, {}).status == 404
    assert "font-src 'self'" in CSP


def test_svg_diagrams_use_the_same_font(app):
    for path, q in (("/plan", {"class": ["11A"]}), ("/map", {"class": ["11A"]}), ("/map", {"class": ["11A"], "all": ["1"]})):
        page = app.handle("GET", path, q, {}, {}).body.decode("utf-8")
        svgs = re.findall(r"<svg[^>]*>", page)
        assert svgs
        for tag in svgs:
            assert "font-family=\"Inter, system-ui, &quot;Segoe UI&quot;" in tag


def test_pages_have_no_outside_urls(app):
    codes = [r["c"] for r in rdb.run(app.db, "MATCH (s:Student) RETURN s.code AS c")]
    pages = [("/", {}), ("/", {"class": ["6A"]}), ("/plan", {}), ("/plan", {"class": ["11A"]}), ("/plan", {"class": ["6A"]}),
             ("/map", {"class": ["11A"]}), ("/map", {"class": ["11A"], "all": ["1"]}), ("/enter", {}), ("/retest", {}),
             ("/retest", {"after": ["retest"]}), ("/quiz", {}), ("/search", {"q": ["1/2 + 1/3"]}), ("/skill/F03", {})]
    pages += [(f"/student/{c}", {}) for c in codes]
    for path, q in pages:
        page = app.handle("GET", path, q, {}, {}).body.decode("utf-8")
        found = [u for u in re.findall(r"https?://[^\s\"'<>)]+", page) if not u.startswith(REPO)]
        assert not found, (path, found)
    assert not re.search(r"https?://", CSS) and not re.search(r"https?://", plan_mod.PRINT_CSS)


def test_research_sources_stay_visible_as_doi_text(app):
    page = app.handle("GET", "/student/5A02", {}, {}, {}).body.decode("utf-8")
    assert "doi:10.1016/j.tics.2012.11.004" in page


def test_video_uses_the_local_font():
    with open(os.path.join(ROOT, "video", "src", "Video.tsx"), encoding="utf-8") as f:
        src = f.read()
    assert "Inter" in src and f'staticFile("fonts/{WOFF2}")' in src
    assert "googleapis" not in src and "@remotion/google-fonts" not in src
