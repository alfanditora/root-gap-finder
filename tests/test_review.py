"""Final QA round: the option -> misconception audit table, and the links fixed after reading it."""
import csv
import io
import os
import subprocess
import sys

from conftest import ROOT

TABLE = os.path.join(ROOT, "docs", "review", "option_misconception_table.csv")


def table_rows():
    with open(TABLE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_review_table_is_up_to_date_with_the_packs():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "option_table.py"), "--stdout"],
                         capture_output=True, text=True, check=True).stdout
    with open(TABLE, encoding="utf-8", newline="") as f:          # line endings may differ after a git checkout
        assert f.read().replace("\r\n", "\n") == out.replace("\r\n", "\n")
    rows = list(csv.DictReader(io.StringIO(out)))
    assert {r["pack"] for r in rows} == {"fractions", "decimals", "percent", "algebra", "trig", "complex"}
    for r in rows:
        if r["correct"] == "yes":
            assert not r["misconception_id"], r
        if r["misconception_id"]:
            assert r["misconception"] and r["hinders_skill"], r      # every link points to a real misconception


def by_option(qid, label):
    return next(r for r in table_rows() if r["question_id"] == qid and r["option"] == label)


def test_conjugate_with_swapped_parts_has_a_fitting_misconception():
    r = by_option("C03Q1", "C")                       # 4 + 3i for the conjugate of 3 + 4i
    assert r["misconception_id"] != "MC06"
    assert "swap" in r["misconception"].lower() and r["hinders_skill"] == "C03"


def test_i_squared_as_2i_is_doubling_not_letter_algebra():
    r = by_option("C01Q1", "C")                       # i^2 = 2i
    assert r["misconception_id"] != "MC04"
    assert "doubl" in r["misconception"].lower() and r["hinders_skill"] == "C01"


def test_questions_use_global_words():
    import re
    local = re.compile(r"Rp\s?\d|\bIbu\b|\bMira\b|\bDewi\b|rupiah", re.I)
    for name in os.listdir(os.path.join(ROOT, "packs")):
        for f in ("questions.csv", "options.csv"):
            with open(os.path.join(ROOT, "packs", name, f), encoding="utf-8") as fh:
                assert not local.search(fh.read()), (name, f)
