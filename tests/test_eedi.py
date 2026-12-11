"""Eedi Misconceptions Graph as a reference layer (item 8). Fraction and decimal constructs only, separate store."""
import csv
import os

import pytest

from conftest import FRACTIONS, ROOT
from rootgap import db as rdb
from rootgap.cli import main
from rootgap.eedi import (CREDIT, KEEP_TOPICS, EediError, confirmed_links, filter_rows, load_eedi, read_eedi,
                          suggest_links, write_links)
from rootgap.pack import load_pack, read_pack

REF = os.path.join(ROOT, "reference", "eedi")
DATA = os.path.join(REF, "eedi_fractions_decimals.csv")


@pytest.fixture(scope="module")
def rows():
    return read_eedi(DATA)


@pytest.fixture
def ref(mem, rows):
    load_eedi(mem, rows)
    return mem


def test_filter_keeps_only_fraction_and_decimal_topics():
    raw = [{"TopicName": t, "MisconceptionId": "1", "MisconceptionName": "x", "ConstructId": "2", "ConstructName": "c",
            "SubTopicName": "s", "PercentageMisconceptionExistsInThisConstruct": "5", "SubjectName": "Number"}
           for t in ("Fractions", "Decimals", "Fractions, Decimals and Percentage Equivalence", "Negative Numbers", "Algebra")]
    assert [r["TopicName"] for r in filter_rows(raw)] == [
        "Fractions", "Decimals", "Fractions, Decimals and Percentage Equivalence"]


def test_the_committed_file_is_filtered_and_credited(rows):
    assert len(rows) > 500 and {r["TopicName"] for r in rows} <= set(KEEP_TOPICS)
    notice = open(os.path.join(REF, "NOTICE.md"), encoding="utf-8").read()
    assert CREDIT == "Eedi Misconceptions Graph v1.0 by Eedi, CC BY 4.0, filtered by us"
    assert CREDIT in notice and "https://creativecommons.org/licenses/by/4.0/" in notice
    assert "fb9a4bedf17073a6e793822d7333b90f5a777ae6" in notice          # the exact revision we filtered


def test_load_into_a_separate_store_twice_without_duplicates(ref, rows):
    n = rdb.run(ref, "MATCH (m:EediMisconception) RETURN count(m) AS n")[0]["n"]
    assert n == len({r["MisconceptionId"] for r in rows})
    load_eedi(ref, rows)
    assert rdb.run(ref, "MATCH (m:EediMisconception) RETURN count(m) AS n")[0]["n"] == n
    assert rdb.run(ref, "MATCH (:EediMisconception)-[s:SEEN_IN]->(:EediConstruct) RETURN count(s) AS n")[0]["n"] == len(rows)


def test_refuses_a_store_that_holds_skill_packs(mem, rows):
    load_pack(mem, read_pack(FRACTIONS))
    with pytest.raises(EediError):
        load_eedi(mem, rows)


def test_full_text_search_suggests_similar_misconceptions(ref):
    links = suggest_links(ref, read_pack(FRACTIONS))
    m01 = [l for l in links if l["misconception_id"] == "M01"]
    assert 1 <= len(m01) <= 3
    top = m01[0]["eedi_name"].lower()
    assert "numerator" in top and "denominator" in top
    assert all(l["confirmed"] == "" for l in links)                       # the author confirms, not the tool


def test_only_author_confirmed_links_are_used(ref, tmp_path):
    links = suggest_links(ref, read_pack(FRACTIONS))
    path = str(tmp_path / "links.csv")
    links[0]["confirmed"] = "yes"
    links[1]["confirmed"] = "no"
    write_links(links, path)
    got = confirmed_links(path)
    assert [(l["misconception_id"], l["eedi_id"]) for l in got] == [(links[0]["misconception_id"], links[0]["eedi_id"])]


def test_cli_eedi_load_suggest_links(tmp_path, capsys):
    store, out = str(tmp_path / "eedi.rl"), str(tmp_path / "links.csv")
    assert main(["eedi", "load", DATA, "--db", store]) == 0
    assert main(["eedi", "suggest", "--pack", FRACTIONS, "--db", store, "--out", out]) == 0
    text = capsys.readouterr().out
    assert CREDIT in text and os.path.exists(out)
    with open(out, encoding="utf-8") as f:
        assert {"misconception_id", "eedi_id", "eedi_name", "confirmed"} <= set(next(csv.reader(f)))
    assert main(["eedi", "links", out]) == 0
    assert "No confirmed links yet" in capsys.readouterr().out
    pack_store = str(tmp_path / "f.rl")
    assert main(["load", FRACTIONS, "--db", pack_store]) == 0
    assert main(["eedi", "load", DATA, "--db", pack_store]) == 1


def test_shipped_reference_store_and_candidate_files():
    d = rdb.open_db(os.path.join(ROOT, "data", "eedi.rl"), read_only=True)
    try:
        assert rdb.run(d, "MATCH (m:EediMisconception) RETURN count(m) AS n")[0]["n"] == 1066
        assert rdb.run(d, "MATCH (s:Skill) RETURN count(s) AS n")[0]["n"] == 0        # kept apart from the packs
    finally:
        d.close()
    for pack in ("fractions", "decimals", "percent"):
        with open(os.path.join(ROOT, "packs", pack, "eedi_links.csv"), encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        assert rows and all(r["confirmed"] in ("", "yes", "no") for r in rows)
