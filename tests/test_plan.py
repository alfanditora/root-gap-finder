"""Reteach plan for one class (item 4): `rootgap plan --class 6A`, a printable page, HTML and CSV export."""
import csv
import io
import os
import re

import pytest

from conftest import FRACTIONS, ROOT
from rootgap.cli import main
from rootgap.pack import load_answers, load_pack, read_answers, read_pack
from rootgap.plan import REFORM_LINE, build_plan, format_plan, plan_csv, plan_html
from rootgap.web import App

ANSWERS = os.path.join(ROOT, "examples", "classes", "answers.csv")
PROFILES = os.path.join(ROOT, "examples", "classes", "profiles.csv")
SHIPPED = os.path.join(ROOT, "data", "classes.rl")
BANNED = ["ability", "weak", "low group", "high group", "smart", "slow", "struggling", "lazy", "bad at"]


def profiles():
    with open(PROFILES, encoding="utf-8") as f:
        return {p["student_code"]: p for p in csv.DictReader(f)}


@pytest.fixture
def db(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, read_answers(ANSWERS))
    return mem


def test_plan_covers_only_the_class_and_every_student_once_in_a_list(db):
    p = build_plan(db, "6A")
    in_groups = {c for g in p.groups for c in g.students}
    listed = in_groups | {n.student for n in p.not_sure} | set(p.no_gap)
    want = {c for c, x in profiles().items() if x["class_name"] == "6A"}
    assert listed == want


def test_groups_are_named_by_skill_with_anchor_evidence_and_starting_questions(db):
    p = build_plan(db, "6A")
    prof = profiles()
    for g in p.groups:
        assert g.title.startswith(g.skill_name) and f"({g.skill_id})" in g.title
        assert g.students == sorted(g.students)
        assert g.starting_questions and all(q["id"].startswith(g.skill_id) for q in g.starting_questions)
        assert g.evidence_paths and all(path.split(" > ")[-1] == g.skill_id for path in g.evidence_paths)
    f05 = next(g for g in p.groups if g.skill_id == "F05")
    assert f05.anchor == "CCSS Math 6.NS.4"
    pair = [c for c, x in prof.items() if x["pair"] == "P3"]
    homes = {c: [g.skill_id for g in p.groups if c in g.students] for c in pair}
    assert sorted(h for v in homes.values() for h in v) == ["F05", "F09"]       # same score, different group


def test_not_sure_students_get_one_follow_up_and_no_group(db):
    p = build_plan(db, "6A")
    missing = [c for c, x in profiles().items() if x["class_name"] == "6A" and x["profile"] == "missing"]
    rows = {n.student: n for n in p.not_sure}
    assert len(rows) == len(p.not_sure)                                         # one row per student
    for c in missing:
        assert c in rows and (rows[c].followup is not None or rows[c].check_by_hand)
        assert all(c not in g.students for g in p.groups)


def test_no_gap_list(db):
    p = build_plan(db, "6A")
    no_gap = {c for c, x in profiles().items() if x["class_name"] == "6A" and x["profile"] == "no_gap"}
    assert no_gap <= set(p.no_gap)


def test_wording_never_labels_ability_and_says_to_reform_groups(db):
    p = build_plan(db, "6A")
    for text in (format_plan(p), plan_html(p)):
        low = text.lower()
        assert REFORM_LINE.lower() in low.replace("&#x27;", "'")
        for word in BANNED:
            assert word not in low, word
    assert "re-form" in REFORM_LINE.lower()


def test_csv_export_has_codes_only(db):
    p = build_plan(db, "6A")
    rows = list(csv.DictReader(io.StringIO(plan_csv(p))))
    assert rows and set(rows[0]) == {"class_name", "list", "skill_id", "skill_name", "curriculum", "student_code",
                                     "ask_next"}
    assert all(re.fullmatch(r"6A\d{2}", r["student_code"]) for r in rows)
    assert {r["list"] for r in rows} >= {"reteach group", "not sure yet", "no gap found"}


def test_html_export_is_a_printable_standalone_page(db):
    html = plan_html(build_plan(db, "6A"))
    assert html.startswith("<!doctype html>") and "@media print" in html
    assert "Class 6A" in html and "Not sure yet" in html and "No gap found" in html
    assert "<script" not in html


def test_unknown_class_is_an_error(db):
    with pytest.raises(ValueError):
        build_plan(db, "9Z")


def test_cli_plan_prints_and_exports(tmp_path, capsys):
    store = str(tmp_path / "c.rl")
    assert main(["load", FRACTIONS, "--db", store]) == 0
    assert main(["answers", ANSWERS, "--db", store]) == 0
    capsys.readouterr()
    out_html, out_csv = str(tmp_path / "plan.html"), str(tmp_path / "plan.csv")
    assert main(["plan", "--class", "6A", "--db", store, "--html", out_html, "--csv", out_csv]) == 0
    text = capsys.readouterr().out
    assert "Class 6A" in text and REFORM_LINE in text
    assert os.path.getsize(out_html) > 0 and os.path.getsize(out_csv) > 0
    assert main(["plan", "--class", "9Z", "--db", store]) == 1


def test_web_plan_page_and_csv_download(db):
    app = App(db)
    r = app.handle("GET", "/plan", {"class": ["6A"]}, {}, {})
    assert r.status == 200 and "Class 6A" in r.body.decode("utf-8")
    r = app.handle("GET", "/plan.csv", {"class": ["6A"]}, {}, {})
    assert r.status == 200 and r.headers["Content-Type"].startswith("text/csv")
    assert "attachment" in r.headers["Content-Disposition"]
    r = app.handle("GET", "/plan", {}, {}, {})
    assert r.status == 200 and "6A" in r.body.decode("utf-8")                  # a list of classes to pick from
    assert app.handle("GET", "/plan", {"class": ["<b>"]}, {}, {}).status in (400, 404)


def test_the_shipped_class_store_has_the_plan():
    assert os.path.isfile(SHIPPED), "run: python scripts/build_demo_store.py"
    from rootgap import db as rdb
    d = rdb.open_db(SHIPPED, read_only=True)
    try:
        assert {c for g in build_plan(d, "6A").groups for c in g.students}
    finally:
        d.close()


def test_print_layout_keeps_rows_whole_and_group_titles_tight(db):
    from rootgap.web import CSS
    html = plan_html(build_plan(db, "6A"))
    for css in (html, CSS):
        assert "tr{break-inside:avoid" in css.replace(" ", "")
        assert ".group h2{margin-top:" in css
