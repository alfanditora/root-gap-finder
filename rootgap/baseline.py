"""Baseline test: what does the graph add over the obvious method?

We make up students, each with ONE planted root gap, and ask two methods to find it:
  - Root Gap Finder (this project), and
  - the obvious method: reteach the skill with the most wrong answers (questions that TEST it only; ties by id).
The numbers are whatever they are. The settings below were fixed before the first run and are not tuned.
"""
import random
from dataclasses import dataclass, field

from . import db as rdb
from .diagnose import Diagnoser
from .pack import export_pack, load_answers, load_pack

P_WRONG_AFFECTED = 0.85   # chance of a wrong answer on the planted skill or a skill that needs it
P_WRONG_OTHER = 0.10      # chance of a slip or a guess on every other skill


@dataclass
class SimStudent:
    code: str
    planted: str
    answers: dict          # question id -> label


@dataclass
class BaselineReport:
    n: int
    seed: int
    per_root: int
    ours: dict = field(default_factory=dict)       # found / wrong / not_sure
    base: dict = field(default_factory=dict)       # found / wrong / none
    by_root: dict = field(default_factory=dict)    # planted root -> {"n","ours_found","base_found"}
    ours_with_extras: int = 0                      # planted root is among the likely roots (extra roots allowed)
    rank: str = "all"                              # Diagnoser rank rule used for "ours"


def affected_skills(pack, root):
    """The planted root and every skill that (directly or not) needs it."""
    needs = {}
    for r in pack.requires:
        needs.setdefault(r["requires_id"], set()).add(r["skill_id"])
    seen, todo = {root}, [root]
    while todo:
        for s in needs.get(todo.pop(), ()):
            if s not in seen:
                seen.add(s)
                todo.append(s)
    return seen


def generate_students(pack, seed=1, per_root=20):
    rng = random.Random(seed)
    qskill = {q["id"]: q["skill_id"] for q in pack.questions}
    right = {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}
    wrong_labels = {}
    for o in pack.options:
        if not o["is_correct"]:
            wrong_labels.setdefault(o["question_id"], []).append(o["label"])
    students, n = [], 0
    for root in sorted(s["id"] for s in pack.skills):
        affected = affected_skills(pack, root)
        for _ in range(per_root):
            n += 1
            answers = {}
            for q in pack.questions:
                p = P_WRONG_AFFECTED if qskill[q["id"]] in affected else P_WRONG_OTHER
                if rng.random() < p and wrong_labels.get(q["id"]):
                    answers[q["id"]] = rng.choice(sorted(wrong_labels[q["id"]]))
                else:
                    answers[q["id"]] = right[q["id"]]
            students.append(SimStudent(f"B{n:04d}", root, answers))
    return students


def baseline_pick(answers, right, qskill):
    """The obvious method: the skill with the most wrong answers (by TESTS only), ties by id. None if no wrong answer."""
    wrong = {}
    for q, label in answers.items():
        if label != right[q]:
            wrong[qskill[q]] = wrong.get(qskill[q], 0) + 1
    if not wrong:
        return None
    return sorted(wrong, key=lambda s: (-wrong[s], s))[0]


def run_baseline(db, seed=1, per_root=20, rank="all"):
    """Run both methods on made-up students. Uses a scratch in-memory store; `db` is only read."""
    pack = export_pack(db)
    qskill = {q["id"]: q["skill_id"] for q in pack.questions}
    right = {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}
    students = generate_students(pack, seed, per_root)

    scratch = rdb.open_db(":memory:")
    try:
        load_pack(scratch, pack)
        load_answers(scratch, [{"student_code": s.code, "question_id": q, "label": l}
                               for s in students for q, l in s.answers.items()])
        dg = Diagnoser(scratch, rank=rank)
        rep = BaselineReport(len(students), seed, per_root, rank=rank,
                             ours={"found": 0, "wrong": 0, "not_sure": 0}, base={"found": 0, "wrong": 0, "none": 0})
        for s in students:
            likely = dg.diagnose(s.code).likely_roots
            rep.ours_with_extras += s.planted in likely
            row = rep.by_root.setdefault(s.planted, {"n": 0, "ours_found": 0, "base_found": 0})
            row["n"] += 1
            if likely == [s.planted]:
                rep.ours["found"] += 1
                row["ours_found"] += 1
            elif likely:
                rep.ours["wrong"] += 1
            else:
                rep.ours["not_sure"] += 1
            pick = baseline_pick(s.answers, right, qskill)
            if pick == s.planted:
                rep.base["found"] += 1
                row["base_found"] += 1
            elif pick:
                rep.base["wrong"] += 1
            else:
                rep.base["none"] += 1
    finally:
        scratch.close()
    return rep


def format_baseline(rep):
    def cell(v):
        return f"{v:>4} ({100 * v / rep.n:4.1f}%)"
    lines = [
        f"Root Gap Finder vs the obvious method - {rep.n} made-up students, {rep.per_root} per planted root, seed {rep.seed}"
        + ("" if rep.rank == "all" else f", roots ranked by evidence (--rank {rep.rank})"),
        "Each student has one planted root gap. Higher is better on the first row, lower on the others.",
        "",
        f"{'':36}{'Root Gap Finder':>18}{'Most wrong answers':>22}",
        f"{'planted root found':36}{cell(rep.ours['found']):>18}{cell(rep.base['found']):>22}",
        f"{'wrong root named':36}{cell(rep.ours['wrong']):>18}{cell(rep.base['wrong']):>22}",
        f"{'not sure yet / no root named':36}{cell(rep.ours['not_sure']):>18}{cell(rep.base['none']):>22}",
        f"{'planted root among the likely roots':36}{cell(rep.ours_with_extras):>18}   (ours only; extra roots allowed)",
        "",
        "Found per planted root (ours / most wrong answers), out of " + str(rep.per_root) + " each:",
    ]
    lines += [f"  {root}: {v['ours_found']:>3} / {v['base_found']:>3}" for root, v in sorted(rep.by_root.items())]
    lines += [
        "",
        "Read this carefully: the students are made up, the test assumes our own skill map, and it does not prove",
        "results in a real classroom. 'Found' means the only likely root named was the planted one. 'Wrong root named'",
        "means at least one likely root was not the planted one. Settings were fixed before the first run, not tuned.",
    ]
    return "\n".join(lines)
