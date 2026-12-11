"""Build the shipped single-file stores (all students made up):
    data/fractions.rl  the fraction pack plus the 10-student demo class
    data/eedi.rl       the filtered Eedi Misconceptions Graph reference layer (CC BY 4.0)
    data/classes.rl    all six packs, classes 5A, 5B, 6A (fractions), retests of 6A and 11A (session "retest"), and 11A

    python scripts/build_demo_store.py [path]     (with a path: only the fraction demo store)
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rootgap import db as rdb  # noqa: E402
from rootgap.pack import load_all_packs, load_answers, load_pack, read_answers, read_pack  # noqa: E402


def build(path):
    if os.path.exists(path):
        os.remove(path)
    db = rdb.open_db(path)
    try:
        load_pack(db, read_pack(os.path.join(ROOT, "packs", "fractions")))
        load_answers(db, read_answers(os.path.join(ROOT, "examples", "class_demo.csv")))
    finally:
        db.close()          # closing writes the single file


def build_classes(path):
    """data/classes.rl: all six packs, the made-up classes 5A, 5B, 6A (fractions) and 11A (all packs)."""
    if os.path.exists(path):
        os.remove(path)
    db = rdb.open_db(path)
    try:
        load_all_packs(db, os.path.join(ROOT, "packs"))
        load_answers(db, read_answers(os.path.join(ROOT, "examples", "classes", "answers.csv")))
        load_answers(db, read_answers(os.path.join(ROOT, "examples", "classes", "grade11_answers.csv")))
        load_answers(db, read_answers(os.path.join(ROOT, "examples", "classes", "retest_6A.csv")), session="retest")
        load_answers(db, read_answers(os.path.join(ROOT, "examples", "classes", "retest_11A.csv")), session="retest")
    finally:
        db.close()


def build_eedi(path):
    """data/eedi.rl: the filtered Eedi Misconceptions Graph (CC BY 4.0), in its own store, apart from the packs."""
    from rootgap.eedi import load_eedi, read_eedi

    if os.path.exists(path):
        os.remove(path)
    db = rdb.open_db(path)
    try:
        load_eedi(db, read_eedi(os.path.join(ROOT, "reference", "eedi", "eedi_fractions_decimals.csv")))
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        targets = [(build, sys.argv[1])]
    else:
        targets = [(build, os.path.join(ROOT, "data", "fractions.rl")),
                   (build_classes, os.path.join(ROOT, "data", "classes.rl")),
                   (build_eedi, os.path.join(ROOT, "data", "eedi.rl"))]
    for fn, out in targets:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        fn(out)
        print("Built", out)
