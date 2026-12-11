"""Misconception evidence: optional evidence_ref, evidence_status columns in misconceptions.csv (item 2)."""
from conftest import CLASS_DEMO, DECIMALS, FRACTIONS
from helpers import tiny_pack
from rootgap import db as rdb
from rootgap.check import check_pack
from rootgap.diagnose import Diagnoser
from rootgap.pack import export_pack, load_answers, load_pack, read_answers, read_pack
from rootgap.report import format_diagnosis
from rootgap.web import App


def by_id(rows):
    return {r["id"]: r for r in rows}


def test_fraction_misconceptions_carry_evidence_with_a_status():
    m = by_id(read_pack(FRACTIONS).misconceptions)
    assert m["M01"]["evidence_status"] == "verified" and "https://" in m["M01"]["evidence_ref"]
    assert m["M02"]["evidence_status"] == "verified"
    statuses = {r["evidence_status"] for r in m.values()}
    assert statuses <= {"", "verified", "unverified"}
    assert "unverified" in statuses                           # we say so when we could not open a source
    d = by_id(read_pack(DECIMALS).misconceptions)
    assert d["MD04"]["evidence_status"] in ("verified", "unverified")


def test_old_packs_without_evidence_columns_still_work():
    pack = tiny_pack({"A": []})
    assert check_pack(pack) == []                             # tiny packs have no evidence columns at all


def test_verified_without_a_url_and_bad_status_are_errors():
    pack = tiny_pack({"A": [], "B": [], "C": []})
    m = by_id(pack.misconceptions)
    m["mA"].update(evidence_ref="Smith 2020", evidence_status="verified")              # no URL
    m["mB"].update(evidence_ref="Smith 2020 https://example.org/x", evidence_status="maybe")
    m["mC"].update(evidence_ref="Smith 2020 https://example.org/x", evidence_status="")  # ref with no status
    bad = [p for p in check_pack(pack) if p.kind == "evidence"]
    assert sorted(i for p in bad for i in p.ids) == ["mA", "mB", "mC"]


def test_unverified_without_url_is_allowed():
    pack = tiny_pack({"A": []})
    by_id(pack.misconceptions)["mA"].update(evidence_ref="Smith 2020 (could not open)", evidence_status="unverified")
    assert check_pack(pack) == []


def test_evidence_is_in_the_graph_and_exported(mem):
    load_pack(mem, read_pack(FRACTIONS))
    rows = rdb.run(mem, "MATCH (m:Misconception {id:'M01'})-[:REPORTED_IN]->(s:Source) RETURN s.status AS st, s.ref AS ref")
    assert rows and rows[0]["st"] == "verified"
    load_pack(mem, read_pack(FRACTIONS))
    assert rdb.run(mem, "MATCH (:Misconception {id:'M01'})-[r:REPORTED_IN]->() RETURN count(r) AS n")[0]["n"] == 1
    m = by_id(export_pack(mem).misconceptions)
    assert m["M01"]["evidence_status"] == "verified" and m["M04"]["evidence_status"] == ""


def test_diagnosis_shows_the_source_status(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, read_answers(CLASS_DEMO))
    d = Diagnoser(mem).diagnose("S001")                       # S001 chose 2/5 for 1/2 + 1/3 (M01)
    e = next(e for f in d.findings for e in f.evidence if e.misconception_id == "M01")
    assert e.source_status == "verified" and e.source_ref
    text = format_diagnosis(d)
    assert "verified source" in text
    html = App(mem).handle("GET", "/student/S001", {}, {}, {}).body.decode("utf-8")
    assert "verified source" in html
