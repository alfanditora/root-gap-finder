"""Visual explanation (round 4): path diagrams, one class at a time, the class skill map, "How Relate found this"."""
import csv
import html
import os
import re

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap import diagnose
from rootgap.plan import build_plan
from rootgap.visual import PACKS, pack_of
from rootgap.web import App

SHIPPED = os.path.join(ROOT, "data", "classes.rl")


@pytest.fixture(scope="module")
def store():
    d = rdb.open_db(SHIPPED, read_only=True)
    yield d
    d.close()


@pytest.fixture(scope="module")
def app(store):
    return App(store, store_name="data/classes.rl")


def get(app, path, query=None):
    r = app.handle("GET", path, query or {}, {}, {})
    return r.status, r.body.decode("utf-8")


def sections(page, cls):
    """{skill id: html of its group card}."""
    parts = re.split(r'(?=<section class="group[^"]*" id="g-)', page)
    out = {}
    for p in parts[1:]:
        sid = re.match(r'<section class="group[^"]*" id="g-([A-Z0-9]+)"', p).group(1)
        out[sid] = p.split("</section>")[0]
    return out


# ------------------------------------------------------------------ packs and colours

def test_every_pack_skill_has_a_pack_and_colour():
    for name in os.listdir(os.path.join(ROOT, "packs")):
        with open(os.path.join(ROOT, "packs", name, "skills.csv"), encoding="utf-8") as f:
            for row in csv.DictReader(f):
                assert pack_of(row["id"]) == name
    assert len({p["colour"] for p in PACKS.values()}) == len(PACKS) == 6


# ------------------------------------------------------------------ 1. path diagram

def test_every_group_has_a_path_diagram_drawn_from_its_evidence(app, store):
    plan = build_plan(store, "11A")
    _, page = get(app, "/plan", {"class": ["11A"]})
    cards = sections(page, "11A")
    assert set(cards) == {g.skill_id for g in plan.groups}
    for g in plan.groups:
        card = cards[g.skill_id]
        assert card.count("<svg") == 1, g.skill_id
        top = g.path_details[:3]
        want = {s for d in top for s in d.path}
        drawn = set(re.findall(r'data-skill="([A-Z0-9]+)"', card.split("</svg>")[0]))
        assert drawn == want, g.skill_id
        assert f'data-root="{g.skill_id}"' in card
        # The old text list is still there, inside a <details>, with every evidence path.
        details = card.split("<details", 1)[1]
        for p in g.evidence_paths:
            assert html.escape(p) in details
        more = len(g.path_details) - len(top)
        if more:
            assert f"+{more} more path" in card


def test_path_details_match_the_diagnosis(store):
    plan = build_plan(store, "11A")
    dg = diagnose.Diagnoser(store)
    for g in plan.groups:
        seen = {}
        for code in g.students:
            f = next(x for x in dg.diagnose(code).findings if x.root == g.skill_id)
            for e in f.evidence:
                seen.setdefault(" > ".join(e.path), set()).add(code)
        assert [d.text for d in g.path_details] == g.evidence_paths
        for d in g.path_details:
            assert d.students == len(seen[d.text])
            assert d.path[-1] == g.skill_id


def test_cross_pack_path_for_11A_is_drawn(app):
    _, page = get(app, "/plan", {"class": ["11A"]})
    card = sections(page, "11A")["F03"]
    svg = card.split("</svg>")[0]
    for sid in ("T04", "A05", "F03"):
        assert f'data-skill="{sid}"' in svg
    assert 'class="edge cross"' in svg
    for pack in ("trig", "algebra", "fractions"):        # text labels, not colour alone
        assert pack in svg
    assert "Legend" in page or "legend" in page


# ------------------------------------------------------------------ 2. one class at a time

def test_class_view_shows_one_class_default_11A(app, store):
    status, page = get(app, "/")
    assert status == 200
    assert 'name="class"' in page and '<option value="11A" selected' in page
    assert "11A01" in page and "6A01" not in page
    codes = set(re.findall(r'href="/student/([A-Za-z0-9_-]+)"', page))
    in_class = {r["c"] for r in rdb.run(store, "MATCH (s:Student)-[:IN_CLASS]->(:Class {name:'11A'}) RETURN s.code AS c")}
    assert codes and codes <= in_class
    _, six = get(app, "/", {"class": ["6A"]})
    codes6 = set(re.findall(r'href="/student/([A-Za-z0-9_-]+)"', six))
    assert codes6 and not codes6 & in_class


def test_summary_strip_numbers_come_from_the_plan(app, store):
    plan = build_plan(store, "11A")
    _, page = get(app, "/", {"class": ["11A"]})
    strip = page.split('class="summary"', 1)[1].split("</div>", 1)[0]
    students = len({c for g in plan.groups for c in g.students} | {n.student for n in plan.not_sure}
                   | set(plan.no_gap) | set(plan.no_answers))
    for n, label in ((students, "students"), (len(plan.groups), "reteach groups"),
                     (len({n.student for n in plan.not_sure}), "not sure yet"), (len(plan.no_gap), "no gap found")):
        assert re.search(rf"<b>{n}</b>\s*{label}", strip), label


def test_no_fraction_only_wording_left(app):
    for path, q in (("/", {}), ("/plan", {"class": ["11A"]}), ("/map", {"class": ["11A"]})):
        _, page = get(app, path, q)
        assert "fraction skill pack" not in page.lower() and "fraction pack" not in page.lower()
        assert "six skill packs" in page and "not teacher-reviewed" in page


def test_skill_names_are_shown_with_codes(app):
    _, page = get(app, "/", {"class": ["11A"]})
    assert "Combine like terms (A02)" in page
    _, plan = get(app, "/plan", {"class": ["11A"]})
    assert "Combine like terms (A02)" in plan


# ------------------------------------------------------------------ 3. class skill map

def test_skill_map_has_every_skill_and_requires_edge(app, store):
    status, page = get(app, "/map", {"class": ["11A"], "all": ["1"]})
    assert status == 200
    skills = {r["id"] for r in rdb.run(store, "MATCH (s:Skill) RETURN s.id AS id")}
    edges = {(r["a"], r["b"]) for r in rdb.run(store, "MATCH (a:Skill)-[:REQUIRES]->(b:Skill) RETURN a.id AS a, b.id AS b")}
    svg = page.split("<svg", 1)[1].split("</svg>")[0]
    assert set(re.findall(r'<g class="node[^"]*" data-skill="([A-Z0-9]+)"', svg)) == skills
    assert len(re.findall(r'<g class="node', svg)) == len(skills)
    drawn = set(re.findall(r'data-from="([A-Z0-9]+)" data-to="([A-Z0-9]+)"', svg))
    assert drawn == edges


def test_skill_map_heat_counts_and_links(app, store):
    plan = build_plan(store, "11A")
    counts = {g.skill_id: len(g.students) for g in plan.groups}
    _, page = get(app, "/map", {"class": ["11A"], "all": ["1"]})
    for sid, n in counts.items():
        node = page.split(f'data-skill="{sid}"', 1)[1].split("</g>", 1)[0]
        assert f'data-count="{n}"' in node
        assert f"{n} student" in node
        assert f"#g-{sid}" in page.split(f'data-skill="{sid}"', 1)[0].rsplit("<a", 1)[1]
    assert re.search(r"<title>[^<]*\(A02\)[^<]*6\.EE\.4[^<]*</title>", page)


def test_skill_map_layers_follow_the_longest_prerequisite_chain(app, store):
    _, page = get(app, "/map", {"class": ["11A"], "all": ["1"]})
    layer = {s: int(l) for s, l in re.findall(r'data-skill="([A-Z0-9]+)" data-layer="(\d+)"', page)}
    for r in rdb.run(store, "MATCH (a:Skill)-[:REQUIRES]->(b:Skill) RETURN a.id AS a, b.id AS b"):
        assert layer[r["a"]] > layer[r["b"]]
    for s, l in layer.items():
        if l:
            assert any(layer[r["b"]] == l - 1 for r in rdb.run(
                store, "MATCH (:Skill {id:$s})-[:REQUIRES]->(b:Skill) RETURN b.id AS b", {"s": s}))


def test_default_map_shows_roots_and_their_prerequisite_chain(app, store):
    _, page = get(app, "/map", {"class": ["11A"]})
    shown = set(re.findall(r'<g class="node[^"]*" data-skill="([A-Z0-9]+)"', page))
    roots = {g.skill_id for g in build_plan(store, "11A").groups}
    chain = {r["id"] for r in rdb.run(store, "MATCH (s:Skill)-[:REQUIRES*0..]->(p:Skill) WHERE s.id IN $r RETURN DISTINCT p.id AS id",
                                      {"r": list(roots)})}
    assert shown == chain
    assert "all=1" in page


def test_map_refuses_a_bad_class(app):
    assert get(app, "/map", {"class": ["<b>"]})[0] in (400, 404)
    assert get(app, "/map", {"class": ["9Z"]})[0] == 404


# ------------------------------------------------------------------ 4. how Relate found this

def test_how_relate_found_this_shows_the_real_queries(app, store):
    _, page = get(app, "/plan", {"class": ["11A"]})
    cards = sections(page, "11A")
    n_nodes = rdb.run(store, "MATCH (n) RETURN count(n) AS n")[0]["n"]
    n_rels = rdb.run(store, "MATCH ()-[r]->() RETURN count(r) AS n")[0]["n"]
    for sid, card in cards.items():
        box = card.split('<details class="how"', 1)[1].split("</details>", 1)[0]
        for name, q in diagnose.QUERIES.items():
            assert html.escape(q["cypher"]) in box, (sid, name)
            for feature in q["features"]:
                assert html.escape(feature) in box
        assert "data/classes.rl" in box
        assert f"{n_nodes:,} nodes" in box and f"{n_rels:,} relationships" in box


def test_the_query_constants_are_the_ones_the_diagnoser_runs(store, monkeypatch):
    ran = []
    real = rdb.run

    def spy(db, cypher, params=None):
        ran.append(cypher)
        return real(db, cypher, params)

    monkeypatch.setattr(diagnose.rdb, "run", spy)
    dg = diagnose.Diagnoser(store)
    dg.diagnose("11A23")
    for q in diagnose.QUERIES.values():
        assert q["cypher"] in ran
