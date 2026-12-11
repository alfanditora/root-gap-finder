"""Write the made-up demo classes (5A, 5B, 6A on fractions; 11A on all six packs) to examples/classes/. Fixed seed, so the files never drift.

    python scripts/make_demo_classes.py [seed]
"""
import csv
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rootgap.pack import read_all_packs, read_pack  # noqa: E402
from rootgap.synth import DEFAULT_SEED, G11_SEED, generate_classes, generate_grade11, generate_retest  # noqa: E402

OUT = os.path.join(ROOT, "examples", "classes")


def write(rows, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SEED
    pack = read_pack(os.path.join(ROOT, "packs", "fractions"))
    rows, profiles = generate_classes(pack, seed)
    os.makedirs(OUT, exist_ok=True)
    write(rows, os.path.join(OUT, "answers.csv"))
    write(profiles, os.path.join(OUT, "profiles.csv"))
    write(generate_retest(pack, profiles, "6A", seed), os.path.join(OUT, "retest_6A.csv"))
    g_rows, g_profiles = generate_grade11(read_all_packs(os.path.join(ROOT, "packs")))
    write(g_rows, os.path.join(OUT, "grade11_answers.csv"))
    write(g_profiles, os.path.join(OUT, "grade11_profiles.csv"))
    # Demo retest of 11A after reteaching: two students keep their root, one gets a new root, the rest clear it.
    write(generate_retest(read_all_packs(os.path.join(ROOT, "packs")), g_profiles, "11A", G11_SEED, stuck_n=2, moved_n=1),
          os.path.join(OUT, "retest_11A.csv"))
    print(f"Wrote {len(g_profiles)} made-up Grade 11 students, {len(g_rows)} answers")
    print(f"Wrote {len(profiles)} made-up students, {len(rows)} answers to {OUT} (seed {seed})")
