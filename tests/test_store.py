"""The single-file store judges can inspect must match what the code builds."""
import importlib.util
import os

import pytest

from conftest import ROOT
from rootgap import db as rdb
from rootgap.check import check_db
from rootgap.cli import main
from rootgap.groups import class_view

SHIPPED = os.path.join(ROOT, "data", "fractions.rl")


def load_builder():
    spec = importlib.util.spec_from_file_location("build_demo_store", os.path.join(ROOT, "scripts", "build_demo_store.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def summary(path):
    db = rdb.open_db(path, read_only=True)
    try:
        counts = {k: rdb.run(db, f"MATCH (n:{k}) RETURN count(n) AS n")[0]["n"]
                  for k in ("Skill", "Question", "Option", "Misconception", "Student")}
        counts["CHOSE"] = rdb.run(db, "MATCH ()-[r:CHOSE]->() RETURN count(r) AS n")[0]["n"]
        view = class_view(db)
        return counts, [(g.skill_id, g.students) for g in view.groups], check_db(db)
    finally:
        db.close()


def test_builder_makes_a_single_file_store(tmp_path):
    out = str(tmp_path / "f.rl")
    load_builder().build(out)
    assert os.path.isfile(out)
    assert os.listdir(tmp_path) == ["f.rl"]            # nothing else beside it
    counts, groups, problems = summary(out)
    assert counts == {"Skill": 12, "Question": 36, "Option": 144, "Misconception": 26, "Student": 10, "CHOSE": 295}
    assert ("F10", ["S001", "S010"]) in groups and problems == []


def test_builder_replaces_an_existing_file(tmp_path):
    out = str(tmp_path / "f.rl")
    b = load_builder()
    b.build(out)
    b.build(out)
    assert summary(out)[0]["Student"] == 10


def test_the_shipped_store_matches_the_builder(tmp_path):
    assert os.path.isfile(SHIPPED), "run: python scripts/build_demo_store.py"
    out = str(tmp_path / "again.rl")
    load_builder().build(out)
    assert summary(SHIPPED) == summary(out)


def test_the_shipped_store_works_from_the_command_line(capsys):
    assert main(["groups", "--db", SHIPPED]) == 0
    out = capsys.readouterr().out
    assert "Reteach Add and subtract fractions, different denominators (F10)" in out
    assert main(["search", "1/2 + 1/3", "--db", SHIPPED]) == 0
    assert "F10" in capsys.readouterr().out
