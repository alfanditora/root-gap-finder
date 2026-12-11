"""Made-up demo classes (Class 5A, 5B, 6A) with planted answer profiles.

All students are made up. The profiles below are written to show what the tool does; they make NO claim about how
common any gap or misconception is in real classrooms.

Profiles
  pair        two students with the same score and a different planted root ("same score, different gap")
  one_root    every question on the root wrong; each question on a skill that needs it wrong with chance 1/2
  two_roots   the same for two roots that do not depend on each other
  slip_prone  no planted root; each answer is a slip (a random wrong option) with chance 0.15
  guesser     picks a random option on every question
  missing     planted root with 2 wrong answers, 1 left blank, its earlier skills left blank, and some other
              questions left blank: the tool should say "not sure yet", never guess
  no_gap      everything right, sometimes one slip
  cross_pack  (Grade 11 only) every question wrong on a chain of skills across packs, ending in an earlier-pack root,
              e.g. trig T04 <- algebra A05 <- fractions F03

Grade 11 (class 11A) answers every question of all six packs; the other classes answer the fraction pack only.
"""
import random

from .baseline import affected_skills

CLASSES = ("5A", "5B", "6A")
SIZES = {"5A": 28, "5B": 26, "6A": 30}
DEFAULT_SEED = 2026

# Same score, different gap: skills whose questions are all answered wrong. Scores match inside each pair.
PAIRS = {
    "5A": [("P1", ["F04", "F08"], "F04", ["F05", "F08"], "F05")],    # both miss comparing; different reasons
    "5B": [("P2", ["F10"], "F10", ["F12"], "F12")],
    "6A": [("P3", ["F05", "F10"], "F05", ["F09", "F10"], "F09"),    # both miss adding unlike fractions
           ("P4", ["F03"], "F03", ["F06"], "F06")],
}
MIX = {"missing": 2, "guesser": 2, "slip_prone": 3, "two_roots": 3, "no_gap": 4}   # the rest: one_root


class _Answers:
    """Picks options from the pack. Planted wrong answers prefer a misconception that hinders the same skill."""

    def __init__(self, pack):
        self.skill_of = {q["id"]: q["skill_id"] for q in pack.questions}
        self.by_skill = {}
        for q in pack.questions:
            self.by_skill.setdefault(q["skill_id"], []).append(q["id"])
        hinders = {m["id"]: m["hinders_skill_id"] for m in pack.misconceptions}
        self.right, self.labels, wrong = {}, {}, {}
        for o in sorted(pack.options, key=lambda o: (o["question_id"], o["label"])):
            q = o["question_id"]
            self.labels.setdefault(q, []).append(o["label"])
            if o["is_correct"]:
                self.right[q] = o["label"]
            else:
                wrong.setdefault(q, []).append(o)
        self.planted_wrong = {}
        for q, opts in wrong.items():
            own = [o for o in opts if hinders.get(o["misconception_id"]) == self.skill_of[q]]
            plain = [o for o in opts if not o["misconception_id"]]
            self.planted_wrong[q] = (own or plain or opts)[0]["label"]
        self.questions = sorted(self.skill_of)

    def wrong_any(self, rng, q):
        return rng.choice([l for l in self.labels[q] if l != self.right[q]])


def _skills_with_prereqs(pack):
    return sorted({r["skill_id"] for r in pack.requires})


def _independent_pair(rng, pack, skills):
    while True:
        a, b = sorted(rng.sample(skills, 2))
        if b not in affected_skills(pack, a) and a not in affected_skills(pack, b):
            return a, b


def generate_classes(pack, seed=DEFAULT_SEED):
    """Return (answer rows, profile rows). Same pack and seed -> same data."""
    rng = random.Random(seed)
    ans = _Answers(pack)
    skills = sorted(s["id"] for s in pack.skills)
    prereqs = {}
    for r in pack.requires:
        prereqs.setdefault(r["skill_id"], []).append(r["requires_id"])

    rows, profiles = [], []
    for cls in CLASSES:
        plan = []                                    # (profile, planted roots, pair, answers)
        for name, wrong_a, root_a, wrong_b, root_b in PAIRS[cls]:
            for wrong, root in ((wrong_a, root_a), (wrong_b, root_b)):
                a = {q: (ans.planted_wrong[q] if ans.skill_of[q] in wrong else ans.right[q]) for q in ans.questions}
                plan.append(("pair", [root], name, a))
        kinds = [k for k, n in MIX.items() for _ in range(n)]
        kinds += ["one_root"] * (SIZES[cls] - len(plan) - len(kinds))
        for kind in kinds:
            plan.append(_one(kind, rng, pack, ans, skills, prereqs))
        rng.shuffle(plan)
        for n, (kind, roots, pair, answers) in enumerate(plan, start=1):
            code = f"{cls}{n:02d}"
            profiles.append({"class_name": cls, "student_code": code, "profile": kind,
                             "planted_roots": " ".join(sorted(roots)), "pair": pair})
            rows += [{"student_code": code, "question_id": q, "label": answers[q], "class_name": cls}
                     for q in ans.questions if q in answers]
    return rows, profiles


def _one(kind, rng, pack, ans, skills, prereqs):
    right, wrong = ans.right, ans.planted_wrong

    def rooted(roots):
        hit = set().union(*(affected_skills(pack, r) for r in roots))
        a = {}
        for q in ans.questions:
            s = ans.skill_of[q]
            if s in roots or (s in hit and rng.random() < 0.5):
                a[q] = wrong[q]
            else:
                a[q] = right[q]
        return a

    if kind == "one_root":
        root = rng.choice(skills)
        return kind, [root], "", rooted([root])
    if kind == "two_roots":
        roots = list(_independent_pair(rng, pack, skills))
        return kind, roots, "", rooted(roots)
    if kind == "slip_prone":
        return kind, [], "", {q: (ans.wrong_any(rng, q) if rng.random() < 0.15 else right[q]) for q in ans.questions}
    if kind == "guesser":
        return kind, [], "", {q: rng.choice(ans.labels[q]) for q in ans.questions}
    if kind == "no_gap":
        a = dict(right)
        if rng.random() < 0.5:
            q = rng.choice(ans.questions)
            a[q] = ans.wrong_any(rng, q)
        return kind, [], "", a
    if kind == "missing":
        root = rng.choice(_skills_with_prereqs(pack))
        a = {}
        root_qs = [q for q in ans.questions if ans.skill_of[q] == root]
        for q in root_qs[:2]:
            a[q] = wrong[q]                          # two wrong answers on the root, the third left blank
        for q in ans.questions:
            s = ans.skill_of[q]
            if s == root or s in prereqs[root]:
                continue                             # earlier skills left blank: nothing to check them with
            if rng.random() < 0.7:
                a[q] = right[q]
        return kind, [root], "", a
    raise ValueError(kind)


def generate_retest(pack, profiles, class_name="6A", seed=DEFAULT_SEED, stuck_n=2, moved_n=2):
    """Made-up retest answers after reteaching, for students with planted roots in one class.

    The retest asks the questions on each planted root and on the skills that directly need it. `stuck_n` students still
    get the root wrong (remaining), `moved_n` now get it right but miss a later skill (new), the rest get everything
    right (cleared).
    """
    rng = random.Random(seed + 1)
    ans = _Answers(pack)
    needs = {}
    for r in pack.requires:
        needs.setdefault(r["requires_id"], []).append(r["skill_id"])
    students = [p for p in profiles if p["class_name"] == class_name and p["planted_roots"]
                and p["profile"] in ("one_root", "two_roots", "pair", "cross_pack")]
    rng.shuffle(students)
    movers = [p for p in students if all(needs.get(r) for r in p["planted_roots"].split())]
    moved = movers[:moved_n]
    stuck = [p for p in students if p not in moved][:stuck_n]
    rows = []
    for p in sorted(students, key=lambda p: p["student_code"]):
        roots = p["planted_roots"].split()
        later = sorted({s for r in roots for s in needs.get(r, [])})
        for q in ans.questions:
            skill = ans.skill_of[q]
            if skill not in roots and skill not in later:
                continue
            wrong = (p in stuck and skill in roots) or (p in moved and skill == min(needs[roots[0]]))
            rows.append({"student_code": p["student_code"], "question_id": q,
                         "label": ans.planted_wrong[q] if wrong else ans.right[q], "class_name": class_name})
    return rows


# ---------------------------------------------------------------- Grade 11 (all packs)
G11_CLASS, G11_SIZE, G11_SEED = "11A", 28, DEFAULT_SEED + 11
# Same score, different gap: (pair, skills all wrong for A, root A, skills all wrong for B, root B).
G11_PAIRS = [("Q1", ["T03", "T04"], "T03", ["A05", "T04"], "A05"),     # both miss solving right triangles
             ("Q2", ["C01", "C02"], "C01", ["A03", "C02"], "A03"),     # both miss multiplying complex numbers
             ("Q3", ["A05", "A06"], "A05", ["A06", "F10"], "F10")]     # both miss equations on both sides
# Errors in a later pack that come from a gap in an earlier one: (skills all wrong, root).
G11_CROSS = [(["F03", "A05", "T04"], "F03"),     # trig <- algebra <- fractions
             (["F06", "A08", "T05"], "F06"),     # slope and radians <- simplifying fractions
             (["A04", "C01"], "A04")]            # complex numbers <- negative numbers
G11_MIX = {"missing": 2, "guesser": 2, "slip_prone": 2, "two_roots": 2, "no_gap": 3}   # the rest: one_root


def generate_grade11(pack, seed=G11_SEED):
    """Made-up Grade 11 class over a merged pack of all six packs. Returns (answer rows, profile rows)."""
    rng = random.Random(seed)
    ans = _Answers(pack)
    late = sorted(s["id"] for s in pack.skills if s["id"][0] in "ATC")       # algebra, trig, complex
    prereqs = {}
    for r in pack.requires:
        prereqs.setdefault(r["skill_id"], []).append(r["requires_id"])

    def all_wrong(skills):
        return {q: (ans.planted_wrong[q] if ans.skill_of[q] in skills else ans.right[q]) for q in ans.questions}

    plan = []
    for name, wrong_a, root_a, wrong_b, root_b in G11_PAIRS:
        plan += [("pair", [root_a], name, all_wrong(wrong_a)), ("pair", [root_b], name, all_wrong(wrong_b))]
    plan += [("cross_pack", [root], "", all_wrong(chain)) for chain, root in G11_CROSS]
    kinds = [k for k, n in G11_MIX.items() for _ in range(n)]
    kinds += ["one_root"] * (G11_SIZE - len(plan) - len(kinds))
    plan += [_one(kind, rng, pack, ans, late, prereqs) for kind in kinds]
    rng.shuffle(plan)
    rows, profiles = [], []
    for n, (kind, roots, pair, answers) in enumerate(plan, start=1):
        code = f"{G11_CLASS}{n:02d}"
        profiles.append({"class_name": G11_CLASS, "student_code": code, "profile": kind,
                         "planted_roots": " ".join(sorted(roots)), "pair": pair})
        rows += [{"student_code": code, "question_id": q, "label": answers[q], "class_name": G11_CLASS}
                 for q in ans.questions if q in answers]
    return rows, profiles
