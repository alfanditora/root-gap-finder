"""Do follow-up questions give the graph an advantage over "most wrong answers"? (made-up data only)"""
import pytest

from conftest import FRACTIONS
from helpers import tiny_pack
from rootgap import baseline
from rootgap import db as rdb
from rootgap import followup
from rootgap.baseline import SimStudent
from rootgap.cli import main
from rootgap.diagnose import Diagnoser
from rootgap.pack import load_answers, load_pack, read_pack
from rootgap.report import format_next


@pytest.fixture(scope="module")
def pack():
    return read_pack(FRACTIONS)


@pytest.fixture
def fdb(pack):
    db = rdb.open_db(":memory:")
    load_pack(db, pack)
    yield db
    db.close()


# ---- 1. setup: what does the current baseline reveal? ----

def test_the_current_baseline_reveals_every_question(pack):
    students = baseline.generate_students(pack, seed=1, per_root=2)
    assert all(len(s.answers) == len(pack.questions) == 36 for s in students)
    assert all(followup.initial_reveal(pack, "full", s) == set(s.answers) for s in students)


def test_short_quiz_reveals_one_question_per_skill(pack):
    s = baseline.generate_students(pack, seed=1, per_root=1)[0]
    shown = followup.initial_reveal(pack, "short", s)
    assert len(shown) == 12
    assert shown == {f"F{n:02d}Q1" for n in range(1, 13)}
    assert shown < set(s.answers)                       # the rest stays hidden


# ---- 4. tests the task asked for ----

def test_budget_zero_reproduces_the_old_baseline_numbers_exactly(fdb):
    rep = followup.run_followup_study(fdb, seed=1, per_root=20, quiz="full", max_budget=3)
    assert (rep.ours[0]["found"], rep.ours[0]["wrong"], rep.ours[0]["not_sure"]) == (170, 59, 11)   # README, seed 1
    assert (rep.base[0]["found"], rep.base[0]["wrong"], rep.base[0]["none"]) == (187, 53, 0)
    old = baseline.run_baseline(fdb, seed=2, per_root=5)
    new = followup.run_followup_study(fdb, seed=2, per_root=5, quiz="full", max_budget=1)
    assert {k: new.ours[0][k] for k in ("found", "wrong", "not_sure")} == old.ours
    assert {k: new.base[0][k] for k in ("found", "wrong", "none")} == old.base


def test_with_every_answer_already_shown_follow_ups_change_nothing(fdb):
    rep = followup.run_followup_study(fdb, seed=1, per_root=5, quiz="full", max_budget=3)
    for b in (1, 2, 3):
        assert rep.ours[b] == rep.ours[0] and rep.base[b] == rep.base[0]
        assert rep.ours[b]["asked"] == 0 and rep.base[b]["asked"] == 0


def test_same_seed_same_output(fdb):
    a = followup.run_followup_study(fdb, seed=3, per_root=4, quiz="short", max_budget=3)
    b = followup.run_followup_study(fdb, seed=3, per_root=4, quiz="short", max_budget=3)
    c = followup.run_followup_study(fdb, seed=4, per_root=4, quiz="short", max_budget=3)
    assert a == b and a != c


def test_both_methods_get_the_same_budget(fdb):
    rep = followup.run_followup_study(fdb, seed=1, per_root=4, quiz="short", max_budget=3)
    assert rep.budgets == [0, 1, 2, 3]
    for b in rep.budgets:
        assert rep.ours[b]["asked"] <= rep.n * b and rep.base[b]["asked"] <= rep.n * b
        for per_student in (rep.ours_asked_by_student, rep.base_asked_by_student):
            assert all(len(q) <= b for q in per_student[b].values())
    assert rep.ours[3]["asked"] > 0 and rep.base[3]["asked"] > 0        # the short quiz really leaves things to ask


def test_an_extra_question_is_never_one_already_shown(fdb, pack):
    rep = followup.run_followup_study(fdb, seed=1, per_root=4, quiz="short", max_budget=3)
    first = {f"F{n:02d}Q1" for n in range(1, 13)}
    for per_student in (rep.ours_asked_by_student[3], rep.base_asked_by_student[3]):
        for qs in per_student.values():
            assert len(set(qs)) == len(qs) and not (set(qs) & first)


def test_numbers_add_up_for_each_budget(fdb):
    rep = followup.run_followup_study(fdb, seed=2, per_root=4, quiz="short", max_budget=3)
    for b in rep.budgets:
        assert sum(rep.ours[b][k] for k in ("found", "wrong", "not_sure")) == rep.n
        assert sum(rep.base[b][k] for k in ("found", "wrong", "none")) == rep.n


def test_the_question_we_ask_is_the_one_rootgap_next_shows(fdb):
    from conftest import CLASS_DEMO
    from rootgap.pack import read_answers
    load_answers(fdb, read_answers(CLASS_DEMO))
    dg = Diagnoser(fdb)
    d = dg.diagnose("S005")
    q = followup.chosen_followup(d)
    assert q == "F04Q1" and q in format_next(d)
    assert followup.chosen_followup(dg.diagnose("S001")) is None           # likely already: nothing to ask
    assert followup.chosen_followup(dg.diagnose("S004")) is None           # no gap
    assert followup.chosen_followup(dg.diagnose("NOBODY")) is None


# ---- a tiny hand-made case: one follow-up resolves a "not sure yet" ----

def test_one_follow_up_resolves_not_sure_correctly():
    pack = tiny_pack({"A": [], "B": ["A"]})
    # root gap is B: A is fine, B is wrong. The quiz only showed B.
    answers = {**{f"A{i}": "A" for i in (1, 2, 3)}, **{f"B{i}": "B" for i in (1, 2, 3)}}
    s = SimStudent("T1", "B", answers)
    rep = followup.run_followups(pack, [s], {"T1": {"B1", "B2", "B3"}}, max_budget=2)
    assert rep.ours[0] == {"found": 0, "wrong": 0, "not_sure": 1, "asked": 0}        # A untested: not sure yet
    assert rep.ours[1] == {"found": 1, "wrong": 0, "not_sure": 0, "asked": 1}        # one question on A: now likely B
    assert rep.ours_asked_by_student[1]["T1"] == ["A1"]
    assert rep.base[0]["found"] == 1                                                 # the simple method already named B


def test_follow_ups_can_move_the_answer_to_a_deeper_root():
    pack = tiny_pack({"A": [], "B": ["A"]})
    # root gap is A, so B is wrong too. The quiz only showed B.
    answers = {f"{k}{i}": "B" for k in "AB" for i in (1, 2, 3)}
    s = SimStudent("T2", "A", answers)
    rep = followup.run_followups(pack, [s], {"T2": {"B1", "B2", "B3"}}, max_budget=2)
    assert rep.ours[0]["not_sure"] == 1
    assert rep.ours[1]["not_sure"] == 1                      # A1 wrong: only unsure so far
    assert rep.ours[2] == {"found": 1, "wrong": 0, "not_sure": 0, "asked": 2}
    assert rep.base[0]["wrong"] == 1 and rep.base[2]["wrong"] == 1      # names B; nothing wrong seen on A to ask about


def test_baseline_asks_on_the_most_wrong_skill_then_recounts():
    pack = tiny_pack({"A": [], "B": []})
    answers = {"A1": "B", "A2": "B", "A3": "A", "B1": "A", "B2": "A", "B3": "A"}
    s = SimStudent("T3", "A", answers)
    rep = followup.run_followups(pack, [s], {"T3": {"A1", "B1"}}, max_budget=2)
    assert rep.base_asked_by_student[1]["T3"] == ["A2"]               # A has the only wrong answer: ask on A
    assert rep.base_asked_by_student[2]["T3"] == ["A2", "A3"]


def test_accuracy_when_committing():
    assert followup.accuracy({"found": 3, "wrong": 1}) == 0.75
    assert followup.accuracy({"found": 0, "wrong": 0}) is None


def test_averaging_over_seeds_pools_the_counts(fdb):
    reps = [followup.run_followup_study(fdb, seed=s, per_root=2, quiz="short", max_budget=1) for s in (1, 2)]
    avg = followup.average(reps)
    assert avg.n == reps[0].n and avg.seeds == [1, 2]
    assert avg.ours[1]["found"] == pytest.approx((reps[0].ours[1]["found"] + reps[1].ours[1]["found"]) / 2)


# ---- 5. output ----

def test_cli_baseline_followups_prints_both_setups_and_the_caveats(tmp_path, capsys):
    path = str(tmp_path / "f.rl")
    assert main(["load", FRACTIONS, "--db", path]) == 0
    capsys.readouterr()
    assert main(["baseline", "--db", path, "--seed", "1", "--per-root", "2", "--followups", "2"]) == 0
    out = capsys.readouterr().out
    assert "Full quiz" in out and "Short quiz" in out
    assert "Accuracy when committing" in out and "Extra questions asked" in out
    low = out.lower()
    assert "made up" in low and "own skill map" in low and "does not prove" in low
    assert "budget 0" in low and "budget 2" in low


def test_old_baseline_output_is_unchanged_without_the_flag(tmp_path, capsys):
    path = str(tmp_path / "g.rl")
    main(["load", FRACTIONS, "--db", path])
    capsys.readouterr()
    assert main(["baseline", "--db", path, "--seed", "1", "--per-root", "3"]) == 0
    out = capsys.readouterr().out
    assert "Most wrong answers" in out and "Accuracy when committing" not in out


def test_titles_count_the_questions_of_the_packs_used():
    from rootgap.followup import FollowupReport, format_followups
    for quiz, expected in (("full", "all 131 questions answered"), ("short", "45 questions up front")):
        rep = FollowupReport(quiz, 10, [0], n_questions=131, n_skills=45, seeds=[1])
        rep.ours[0] = {"found": 1, "wrong": 1, "not_sure": 8, "asked": 0}
        rep.base[0] = {"found": 1, "wrong": 9, "none": 0, "asked": 0}
        assert expected in format_followups(rep)
