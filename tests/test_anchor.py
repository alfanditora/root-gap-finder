"""Curriculum anchors: pluggable framework columns in skills.csv. Default framework: CCSS Math.

Columns: anchor_framework, anchor_code, anchor_text, anchor_status (verified|unverified). All or none.
Old packs with cp_phase, cp_element, cp_ref still load: read_pack migrates them.
"""
import os

from conftest import CLASS_DEMO, DECIMALS, FRACTIONS, ROOT
from helpers import tiny_pack
from rootgap import db as rdb
from rootgap.check import check_anchors, check_pack
from rootgap.cli import main
from rootgap.diagnose import Diagnoser
from rootgap.pack import ANCHOR_COLUMNS, export_pack, load_answers, load_pack, read_answers, read_pack
from rootgap.report import format_diagnosis
from rootgap.web import App

PACKS = os.path.join(ROOT, "packs")
LEGACY = os.path.join(ROOT, "examples", "other_frameworks", "indonesia_cp_2025")


def by_id(pack):
    return {s["id"]: s for s in pack.skills}


def write_pack(folder, skills_csv):
    folder.mkdir()
    files = {
        "skills.csv": skills_csv,
        "requires.csv": "skill_id,requires_id\n",
        "misconceptions.csv": "id,hinders_skill_id,description\n",
        "questions.csv": "id,skill_id,text\nA1,A,Question\n",
        "options.csv": "id,question_id,label,text,is_correct,misconception_id\nA1A,A1,A,x,1,\nA1B,A1,B,y,0,\n",
    }
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")
    return str(folder)


def test_anchor_columns_are_framework_neutral():
    assert ANCHOR_COLUMNS == ("anchor_framework", "anchor_code", "anchor_text", "anchor_status")


def test_fraction_skills_carry_ccss_anchors():
    s = by_id(read_pack(FRACTIONS))
    assert (s["F10"]["anchor_framework"], s["F10"]["anchor_code"]) == ("CCSS Math", "5.NF.1")
    assert s["F01"]["anchor_code"] == "3.NF.1" and s["F12"]["anchor_code"] == "4.NF.4b"
    assert s["F10"]["anchor_status"] == "verified"
    assert len(s["F10"]["anchor_text"]) < 160                      # a short paraphrase, not a copy


def test_every_shipped_pack_uses_valid_anchors_and_no_local_curriculum_words():
    for name in sorted(os.listdir(PACKS)):
        pack = read_pack(os.path.join(PACKS, name))
        assert [p for p in check_pack(pack, external=_all_ids())
                if p.kind == "anchor"] == [], name
        text = open(os.path.join(PACKS, name, "skills.csv"), encoding="utf-8").read()
        for word in ("Fase", "BSKAP", "Kurikulum", "cp_phase"):
            assert word not in text, (name, word)


def _all_ids():
    return {s["id"] for name in os.listdir(PACKS) for s in read_pack(os.path.join(PACKS, name)).skills}


def test_a_pack_without_anchor_columns_still_reads(tmp_path):
    folder = write_pack(tmp_path / "old", "id,name_en,name_id,keywords\nA,Skill A,Keterampilan A,a\n")
    [skill] = read_pack(folder).skills
    assert all(skill[c] == "" for c in ANCHOR_COLUMNS)


def test_old_cp_columns_are_migrated_to_the_new_columns():
    """The Indonesian 2025 anchors are kept only as an example of another framework."""
    s = by_id(read_pack(LEGACY))
    assert s["F10"]["anchor_framework"] == "Indonesia CP 2025"
    assert s["F10"]["anchor_code"] == "Phase C, Bilangan"
    assert "046/H/KR/2025" in s["F10"]["anchor_text"]
    assert s["F02"]["anchor_code"] == ""                              # unanchored stays unanchored
    assert check_pack(read_pack(LEGACY)) == []


def test_unanchored_skills_are_flagged_as_warnings_not_errors():
    pack = tiny_pack({"A": [], "B": ["A"]})
    assert sorted(i for w in check_anchors(pack) for i in w.ids) == ["A", "B"]
    assert all(w.kind == "unanchored" for w in check_anchors(pack))
    assert check_pack(pack) == []                      # warnings do not block loading
    assert check_anchors(read_pack(FRACTIONS)) == [] and check_anchors(read_pack(DECIMALS)) == []
    assert {i for w in check_anchors(read_pack(LEGACY)) for i in w.ids} == {"F02"}


def test_half_filled_bad_status_or_bad_ccss_code_are_errors():
    pack = tiny_pack({"A": [], "B": [], "C": [], "D": []})
    s = by_id(pack)
    s["A"].update(anchor_framework="CCSS Math", anchor_code="5.NF.1")                     # text, status missing
    s["B"].update(anchor_framework="CCSS Math", anchor_code="5.NF.1", anchor_text="x", anchor_status="maybe")
    s["C"].update(anchor_framework="CCSS Math", anchor_code="Grade 5 fractions", anchor_text="x",
                  anchor_status="verified")                                               # not a CCSS code
    s["D"].update(anchor_framework="My school", anchor_code="Year 5 / unit 3", anchor_text="x",
                  anchor_status="unverified")                                             # other frameworks: free codes
    bad = [p for p in check_pack(pack) if p.kind == "anchor"]
    assert sorted(i for p in bad for i in p.ids) == ["A", "B", "C"]


def test_ccss_code_shapes():
    from rootgap.check import CCSS_CODE
    for ok in ("3.OA.7", "5.NF.1", "4.NF.4b", "K.CC.1", "A-REI.3", "N-CN.7", "G-SRT.8", "F-TF.2", "A-SSE.3a"):
        assert CCSS_CODE.match(ok), ok
    for bad in ("5NF1", "5.NF", "HSA-REI.B.3x", "Grade 5"):
        assert not CCSS_CODE.match(bad), bad


def test_anchor_is_stored_in_the_graph_and_exported(mem):
    load_pack(mem, read_pack(FRACTIONS))
    rows = rdb.run(mem, "MATCH (s:Skill {id:'F10'})-[:ANCHORED_IN]->(o:Outcome) "
                        "RETURN o.framework AS fw, o.code AS code, o.status AS st")
    assert [(r["fw"], r["code"], r["st"]) for r in rows] == [("CCSS Math", "5.NF.1", "verified")]
    load_pack(mem, read_pack(FRACTIONS))               # loading twice does not duplicate outcomes
    assert rdb.run(mem, "MATCH (s:Skill {id:'F10'})-[r:ANCHORED_IN]->() RETURN count(r) AS n")[0]["n"] == 1
    exported = by_id(export_pack(mem))
    assert exported["F10"]["anchor_code"] == "5.NF.1" and exported["F10"]["anchor_status"] == "verified"


def test_the_evidence_path_shows_the_anchor(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, read_answers(CLASS_DEMO))
    dg = Diagnoser(mem)
    assert dg.anchor("F10") == "CCSS Math 5.NF.1"
    text = format_diagnosis(dg.diagnose("S001"))
    assert "CCSS Math 5.NF.1" in text and "Fase" not in text
    html = App(mem).handle("GET", "/student/S001", {}, {}, {}).body.decode("utf-8")
    assert "CCSS Math 5.NF.1" in html


def test_cli_check_prints_unanchored_warnings_but_passes(tmp_path, capsys):
    folder = write_pack(tmp_path / "p", "id,name_en,name_id,keywords\nA,Skill A,,a\n")
    assert main(["check", "--pack", folder]) == 0
    out = capsys.readouterr().out
    assert "unanchored" in out and "OK" in out
    assert main(["check", "--pack", FRACTIONS]) == 0
    assert "unanchored" not in capsys.readouterr().out


def test_the_shipped_store_has_the_anchors():
    db = rdb.open_db(os.path.join(ROOT, "data", "fractions.rl"), read_only=True)
    try:
        n = rdb.run(db, "MATCH (:Skill)-[:ANCHORED_IN]->(o:Outcome {framework:'CCSS Math'}) RETURN count(*) AS n")[0]["n"]
    finally:
        db.close()
    assert n == 12                                     # all 12 fraction skills
