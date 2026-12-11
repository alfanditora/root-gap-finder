"""Print the pack table (skills, questions, misconceptions per pack) that the README shows. Counted from the files.

    python scripts/pack_table.py
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rootgap.pack import pack_table  # noqa: E402

if __name__ == "__main__":
    print(pack_table(os.path.join(ROOT, "packs")), end="")
