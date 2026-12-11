"""Do follow-up questions help? Compare Root Gap Finder with "most wrong answers" when each may ask extra questions.

Made-up data only. Every student has a hidden answer sheet for all questions (from baseline.generate_students).
The initial quiz shows part of it; each extra question reveals one more answer. Both methods get the same budget.

Rules fixed before the first run (not tuned afterwards):
  - short quiz = the first question (lowest id) of each skill;
  - ours asks the question that `rootgap next` shows first (the follow-up of the first "not sure yet" finding);
    it asks nothing when it already has a likely root, no gap, or nothing is left to ask;
  - the baseline asks an unanswered question on the skill with the most wrong answers so far (ties by id),
    skipping skills with no unanswered question left, and asks nothing while it has seen no wrong answer;
  - the budget is a cap: a method that has nothing to ask simply stops.
"""
from dataclasses import dataclass, field

from . import db as rdb
from .baseline import baseline_pick, generate_students
from .diagnose import LIKELY, Diagnoser
from .pack import export_pack, load_answers, load_pack

QUIZZES = ("full", "short")


@dataclass
class FollowupReport:
    quiz: str
    n: int
    budgets: list
    ours: dict = field(default_factory=dict)     # budget -> found / wrong / not_sure / asked (total extra questions)
    base: dict = field(default_factory=dict)     # budget -> found / wrong / none / asked
    ours_asked_by_student: dict = field(default_factory=dict)   # budget -> {code: [question ids asked so far]}
    base_asked_by_student: dict = field(default_factory=dict)
    seed: int | None = None
    seeds: list = field(default_factory=list)
    per_root: int = 0
    n_questions: int = 0
    n_skills: int = 0
    rank: str = "all"


def accuracy(row):
    """found / (found + wrong): how often a committed answer was the planted root. None if nothing was committed."""
    committed = row["found"] + row["wrong"]
    return row["found"] / committed if committed else None


def initial_reveal(pack, quiz, student):
    """The question ids shown before any follow-up."""
    if quiz == "full":
        return set(student.answers)
    if quiz == "short":
        first = {}
        for q in sorted(pack.questions, key=lambda q: q["id"]):
            first.setdefault(q["skill_id"], q["id"])
        return set(first.values())
    raise ValueError(f"quiz must be one of {QUIZZES}")


def chosen_followup(diagnosis):
    """The question `rootgap next` shows first: the follow-up of the first not-sure finding that has one."""
    for f in diagnosis.findings:
        if f.result != LIKELY and f.followup:
            return f.followup.question_id
    return None


def _baseline_ask(revealed, right, qskill, by_skill):
    wrong = {}
    for q, label in revealed.items():
        if label != right[q]:
            wrong[qskill[q]] = wrong.get(qskill[q], 0) + 1
    for skill in sorted(wrong, key=lambda s: (-wrong[s], s)):
        for qid in by_skill[skill]:
            if qid not in revealed:
                return qid
    return None


def run_followups(pack, students, initial, max_budget, rank="all"):
    """Run both methods on `students` with budgets 0..max_budget. `initial` maps student code -> shown question ids."""
    qskill = {q["id"]: q["skill_id"] for q in pack.questions}
    right = {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}
    by_skill = {}
    for q in sorted(pack.questions, key=lambda q: q["id"]):
        by_skill.setdefault(q["skill_id"], []).append(q["id"])

    rep = FollowupReport("", len(students), list(range(max_budget + 1)),
                         n_questions=len(pack.questions), n_skills=len(pack.skills), rank=rank)
    shown_ours = {s.code: set(initial[s.code]) for s in students}
    shown_base = {s.code: set(initial[s.code]) for s in students}
    asked_ours = {s.code: [] for s in students}
    asked_base = {s.code: [] for s in students}

    scratch = rdb.open_db(":memory:")
    try:
        load_pack(scratch, pack)
        load_answers(scratch, [{"student_code": s.code, "question_id": q, "label": s.answers[q]}
                               for s in students for q in sorted(shown_ours[s.code])])
        dg = Diagnoser(scratch, rank=rank)
        for budget in rep.budgets:
            rep.ours_asked_by_student[budget] = {c: list(v) for c, v in asked_ours.items()}   # before spending more
            rep.base_asked_by_student[budget] = {c: list(v) for c, v in asked_base.items()}
            ours = {"found": 0, "wrong": 0, "not_sure": 0, "asked": 0}
            base = {"found": 0, "wrong": 0, "none": 0, "asked": 0}
            new_rows = []
            for s in students:
                d = dg.diagnose(s.code)
                likely = d.likely_roots
                ours["found" if likely == [s.planted] else "wrong" if likely else "not_sure"] += 1
                ours["asked"] += len(asked_ours[s.code])

                seen = {q: s.answers[q] for q in shown_base[s.code]}
                pick = baseline_pick(seen, right, qskill)
                base["found" if pick == s.planted else "wrong" if pick else "none"] += 1
                base["asked"] += len(asked_base[s.code])

                if budget < max_budget:                         # spend one more question each, if there is one to ask
                    q = chosen_followup(d)
                    if q and q not in shown_ours[s.code]:
                        shown_ours[s.code].add(q)
                        asked_ours[s.code].append(q)
                        new_rows.append({"student_code": s.code, "question_id": q, "label": s.answers[q]})
                    q = _baseline_ask(seen, right, qskill, by_skill)
                    if q:
                        shown_base[s.code].add(q)
                        asked_base[s.code].append(q)
            rep.ours[budget], rep.base[budget] = ours, base
            if new_rows:
                load_answers(scratch, new_rows)
    finally:
        scratch.close()
    return rep


def run_followup_study(db, seed=1, per_root=20, quiz="short", max_budget=3, rank="all"):
    """One seed. `db` is only read; students and answers are made up in a scratch store."""
    pack = export_pack(db)
    students = generate_students(pack, seed, per_root)
    initial = {s.code: initial_reveal(pack, quiz, s) for s in students}
    rep = run_followups(pack, students, initial, max_budget, rank)
    rep.quiz, rep.seed, rep.seeds, rep.per_root = quiz, seed, [seed], per_root
    return rep


def average(reports):
    """Mean counts over several seeds (accuracy from these means equals the pooled accuracy)."""
    first = reports[0]
    out = FollowupReport(first.quiz, first.n, first.budgets, per_root=first.per_root,
                         n_questions=first.n_questions, n_skills=first.n_skills, rank=first.rank,
                         seeds=[r.seed for r in reports])
    k = len(reports)
    for b in first.budgets:
        out.ours[b] = {key: sum(r.ours[b][key] for r in reports) / k for key in first.ours[b]}
        out.base[b] = {key: sum(r.base[b][key] for r in reports) / k for key in first.base[b]}
    return out


CAVEAT = ("Read this carefully: the students are made up, the test assumes our own skill map, and it does not prove "
          "results in a real classroom. Rules for the extra questions were fixed before the first run and not tuned.")

TITLES = {"full": "Full quiz (all {q} questions answered up front: nothing is left to ask)",
          "short": "Short quiz (1 question per skill = {s} questions up front, the rest hidden)"}


def format_followups(rep):
    def pct(v):
        return f"{100 * v / rep.n:5.1f}%"

    def acc(row):
        a = accuracy(row)
        return "   n/a" if a is None else f"{100 * a:5.1f}%"

    seeds = ", ".join(str(s) for s in rep.seeds)
    lines = [TITLES[rep.quiz].format(q=rep.n_questions, s=rep.n_skills)
             + ("" if rep.rank == "all" else f" - roots ranked by evidence (--rank {rep.rank})"),
             f"{rep.n} made-up students per seed, seeds: {seeds}. Budget = extra questions each method may ask (a cap).",
             f"{'':9}{'Method':<24}{'Found':>8}{'Wrong':>8}{'Not sure':>10}{'Accuracy when committing':>26}"
             f"{'Extra questions asked':>23}"]
    for b in rep.budgets:
        o, m = rep.ours[b], rep.base[b]
        lines.append(f"budget {b:<2}{'Root Gap Finder':<24}{pct(o['found']):>8}{pct(o['wrong']):>8}{pct(o['not_sure']):>10}"
                     f"{acc(o):>26}{o['asked'] / rep.n:>23.2f}")
        lines.append(f"{'':9}{'Most wrong answers':<24}{pct(m['found']):>8}{pct(m['wrong']):>8}{'-':>10}"
                     f"{acc(m):>26}{m['asked'] / rep.n:>23.2f}")
    return "\n".join(lines)
