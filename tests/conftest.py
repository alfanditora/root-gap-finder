import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from rootgap import db as rdb  # noqa: E402
from rootgap.pack import load_pack, read_pack  # noqa: E402

FRACTIONS = os.path.join(ROOT, "packs", "fractions")
DECIMALS = os.path.join(ROOT, "packs", "decimals")
CLASS_DEMO = os.path.join(ROOT, "examples", "class_demo.csv")


@pytest.fixture
def mem():
    d = rdb.open_db(":memory:")
    yield d
    d.close()


@pytest.fixture
def fractions_db(mem):
    load_pack(mem, read_pack(FRACTIONS))
    return mem
