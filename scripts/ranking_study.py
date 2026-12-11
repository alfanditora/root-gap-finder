"""Root-ranking study (round 3, item 2): fewer false extra roots from random slips?

Every variant is scored on the same made-up students as `rootgap baseline` (full quiz, 20 per planted root).
Variants were chosen on seeds 1-3 only ("design"); seeds 4-5 were looked at once, after the choice ("held out").
The data generator is not changed. Writes the tables to stdout.

    python scripts/ranking_study.py --db data/classes.rl     > docs/results/ranking_study_all_packs.txt
    python scripts/ranking_study.py --db data/fractions.rl   > docs/results/ranking_study_fractions.txt
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rootgap import db as rdb  # noqa: E402
from rootgap.baseline import baseline_pick, generate_students  # noqa: E402
from rootgap.diagnose import CLOSE_RATIO, LIKELY, Diagnoser  # noqa: E402
from rootgap.pack import export_pack, load_answers, load_pack  # noqa: E402

DESIGN, HELD_OUT = (1, 2, 3), (4, 5)


def features(store, seed, per_root=20):
    """Per student: planted root, the simple method's pick, and every root finding (rank 'all') with its evidence."""
    src = rdb.open_db(store, read_only=True)
    try:
        pack = export_pack(src)
    finally:
        src.close()
    qskill = {q["id"]: q["skill_id"] for q in pack.questions}
    right = {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}
    students = generate_students(pack, seed, per_root)
    scratch = rdb.open_db(":memory:")
    try:
        load_pack(scratch, pack)
        load_answers(scratch, [{"student_code": s.code, "question_id": q, "label": l}
                               for s in students for q, l in s.answers.items()])
        dg = Diagnoser(scratch, rank="all")
        rows = []
        for s in students:
            fs = [{"root": f.root, "likely": f.result == LIKELY, "score": f.score,
                   "skills": len({e.skill_id for e in f.evidence})} for f in dg.diagnose(s.code).findings]
            rows.append({"planted": s.planted, "findings": fs, "base": baseline_pick(s.answers, right, qskill)})
        return rows
    finally:
        scratch.close()


def _key(f):
    return (-f["score"], f["root"])


def likely_sorted(fs):
    return sorted((f for f in fs if f["likely"]), key=_key)


def v_all(fs):
    return [f["root"] for f in fs if f["likely"]]


def v_top(fs):
    lk = likely_sorted(fs)
    return [lk[0]["root"]] if lk else []


def v_close(ratio):
    def v(fs):
        lk = likely_sorted(fs)
        return [f["root"] for f in lk if f["score"] >= ratio * lk[0]["score"]][:2] if lk else []
    return v


def v_top_of_all(fs):
    a = sorted(fs, key=_key)
    return [a[0]["root"]] if a and a[0]["likely"] else []


def v_top_of_all_close(ratio):
    def v(fs):
        a = sorted(fs, key=_key)
        if not a or not a[0]["likely"]:
            return []
        return [f["root"] for f in a if f["likely"] and f["score"] >= ratio * a[0]["score"]][:2]
    return v


def needs(rule, test):
    """Rule B: a likely root that fails `test` becomes 'not sure yet', then `rule` picks."""
    return lambda fs: rule([dict(f, likely=f["likely"] and test(f)) for f in fs])


VARIANTS = [
    ("current: every likely root (default, --rank all)", v_all),
    ("A1 top root only, ties by id (--rank top)  CHOSEN", v_top),
    (f"A2 top, plus 2nd if >= {CLOSE_RATIO} x top (--rank close)", v_close(CLOSE_RATIO)),
    ("A3 top, plus 2nd if >= 0.5 x top", v_close(0.5)),
    ("A4 top of ALL roots, only if it is likely", v_top_of_all),
    ("A5 A4, plus 2nd likely if >= 0.8 x top", v_top_of_all_close(0.8)),
    ("B1 likely needs evidence on >= 2 skills", needs(v_all, lambda f: f["skills"] >= 2)),
    ("B2 likely needs >= 3 distinct wrong options", needs(v_all, lambda f: f["score"] >= 3)),
    ("A1 + B2", needs(v_top, lambda f: f["score"] >= 3)),
    ("A4 + B2", needs(v_top_of_all, lambda f: f["score"] >= 3)),
]


def table(rows, title):
    n = len(rows)
    out = [title, f"{'Variant':54}{'Found':>8}{'Wrong':>8}{'Not sure':>10}{'Accuracy when committing':>26}"]
    for name, rule in VARIANTS:
        found = wrong = 0
        for r in rows:
            got = rule(r["findings"])
            found += got == [r["planted"]]
            wrong += bool(got) and got != [r["planted"]]
        acc = f"{100 * found / (found + wrong):.1f}%" if found + wrong else "n/a"
        out.append(f"{name:54}{100 * found / n:7.1f}%{100 * wrong / n:7.1f}%{100 * (n - found - wrong) / n:9.1f}%{acc:>26}")
    bf = sum(r["base"] == r["planted"] for r in rows)
    bw = sum(bool(r["base"]) and r["base"] != r["planted"] for r in rows)
    out.append(f"{'Most wrong answers (the simple method)':54}{100 * bf / n:7.1f}%{100 * bw / n:7.1f}%{'-':>10}"
               f"{100 * bf / (bf + bw):25.1f}%")
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--db", required=True)
    a = p.parse_args(argv)
    by_seed = {s: features(a.db, s) for s in DESIGN + HELD_OUT}
    n = len(by_seed[1])
    print(f"Root-ranking study on {a.db}: {n} made-up students per seed, full quiz, one planted root each.")
    print("Choice rule, fixed before seeds 4-5 were run: highest 'found' on all six packs, seeds 1-3.\n")
    print(table([r for s in DESIGN for r in by_seed[s]], "Design seeds 1-3 (used to choose)") + "\n")
    print(table([r for s in HELD_OUT for r in by_seed[s]], "Held-out seeds 4-5 (looked at once, after the choice)") + "\n")
    print("Made-up students; the generator makes every skill that needs the planted root mostly wrong, which is the\n"
          "evidence the ranking counts, so this test favours ranking. It does not prove results in a real classroom.")


if __name__ == "__main__":
    main()
