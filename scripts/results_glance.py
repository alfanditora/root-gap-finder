"""Print the README "Results at a glance" table, copied from the saved ranking studies in docs/results (not typed).

    python scripts/results_glance.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from readme_numbers import blocks  # noqa: E402

if __name__ == "__main__":
    print(blocks()["glance"], end="")
