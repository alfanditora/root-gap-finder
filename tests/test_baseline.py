import pytest

from conftest import FRACTIONS
from rootgap import baseline
from rootgap import db as rdb
from rootgap.cli import main
from rootgap.pack import export_pack, load_pack, read_pack


@pytest.fixture(scope="module")
def pack():
    return read_pack(FRACTIONS)


def test_same_seed_same_students(pack):
    a = baseline.generate_students(pack, seed=1, per_root=5)
    b = baseline.generate_students(pack, seed=1, per_root=5)
    c = baseline.generate_students(pack, seed=2, per_root=5)
    assert [(s.code, s.planted, s.answers) for s in a] == [(s.code, s.planted, s.answers) for s in b]
    assert [s.answers for s in a] != [s.answers for s in c]


def test_every_student_has_one_planted_root_and_answers_everything(pack):
    students = baseline.generate_students(pack, seed=1, per_root=4)
    assert len(students) == 4 * len(pack.skills)
    assert {s.planted for s in students} == {sk["id"] for sk in pack.skills}
    assert all(set(s.answers) == {q["id"] for q in pack.questions} for s in students)
    assert len({s.code for s in students}) == len(students)
    assert all(len(s.code) <= 12 for s in students)


def test_affected_skills_are_the_root_and_everything_that_needs_it(pack):
    assert baseline.affected_skills(pack, "F01") == {"F01", "F02", "F04", "F06", "F07", "F08", "F09", "F10", "F11", "F12"}
    assert baseline.affected_skills(pack, "F10") == {"F10"}
    assert baseline.affected_skills(pack, "F03") == {"F03", "F04", "F05", "F06", "F08", "F10", "F12"}


def test_planted_skills_are_mostly_wrong_and_others_mostly_right(pack):
    students = baseline.generate_students(pack, seed=3, per_root=30)
    qskill = {q["id"]: q["skill_id"] for q in pack.questions}
    right = {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}
    hit = miss = hit_wrong = miss_wrong = 0
    for s in students:
        aff = baseline.affected_skills(pack, s.planted)
        for q, label in s.answers.items():
            wrong = label != right[q]
            if qskill[q] in aff:
                hit += 1; hit_wrong += wrong
            else:
                miss += 1; miss_wrong += wrong
    assert hit_wrong / hit > 0.7
    assert miss_wrong / miss < 0.2


def test_baseline_picks_the_skill_with_most_wrong_answers_ties_by_id(pack):
    right = {o["question_id"]: o["label"] for o in pack.options if o["is_correct"]}
    qskill = {q["id"]: q["skill_id"] for q in pack.questions}
    answers = dict(right)
    for q in ("F05Q1", "F05Q2", "F04Q1", "F04Q2"):          # two wrong each: tie F04 / F05 -> F04
        answers[q] = "D" if right[q] != "D" else "C"
    assert baseline.baseline_pick(answers, right, qskill) == "F04"
    answers["F05Q3"] = "D" if right["F05Q3"] != "D" else "C"
    assert baseline.baseline_pick(answers, right, qskill) == "F05"
    assert baseline.baseline_pick(dict(right), right, qskill) is None


def test_report_numbers_add_up_and_are_repeatable(pack):
    db = rdb.open_db(":memory:")
    load_pack(db, pack)
    r1 = baseline.run_baseline(db, seed=1, per_root=5)
    r2 = baseline.run_baseline(db, seed=1, per_root=5)
    assert r1 == r2
    n = 5 * len(pack.skills)
    assert r1.n == n
    assert r1.ours["found"] + r1.ours["wrong"] + r1.ours["not_sure"] == n
    assert r1.base["found"] + r1.base["wrong"] + r1.base["none"] == n
    assert sum(v["n"] for v in r1.by_root.values()) == n
    # nothing was written to the real store
    assert rdb.run(db, "MATCH (s:Student) RETURN count(s) AS n")[0]["n"] == 0
    db.close()


def test_cli_baseline_prints_both_methods_and_the_caveats(tmp_path, capsys):
    path = str(tmp_path / "b.rl")
    assert main(["load", FRACTIONS, "--db", path]) == 0
    capsys.readouterr()
    assert main(["baseline", "--db", path, "--seed", "1", "--per-root", "3"]) == 0
    out = capsys.readouterr().out
    assert "Root Gap Finder" in out and "Most wrong answers" in out
    assert "planted root found" in out and "wrong root named" in out and "not sure yet" in out
    low = out.lower()
    assert "made up" in low and "own skill map" in low and "does not prove" in low


def test_report_also_counts_planted_root_found_with_extra_roots(pack, capsys):
    db = rdb.open_db(":memory:")
    load_pack(db, pack)
    r = baseline.run_baseline(db, seed=1, per_root=5)
    db.close()
    assert r.ours["found"] <= r.ours_with_extras <= r.n
    assert "planted root among the likely roots" in baseline.format_baseline(r)
