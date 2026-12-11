"""Ranking roots by evidence (round 3, item 2). Optional: the default still reports every likely root."""
import pytest

from helpers import all_right, tiny_pack
from rootgap.diagnose import LIKELY, WEAKER, Diagnoser
from rootgap.pack import load_answers, load_pack

# A strong root A (3 wrong on A, 3 on C which needs A) and a weak root B (2 slips on B alone).
SKILLS = {"A": [], "B": [], "C": ["A"], "D": ["B"]}
STRONG_AND_WEAK = {"A1": "B", "A2": "C", "A3": "B", "C1": "B", "C2": "C", "C3": "B", "B1": "B", "B2": "C"}


def setup(db, wrong, code="S1"):
    pack = tiny_pack(SKILLS)
    load_pack(db, pack)
    load_answers(db, all_right(pack, code, wrong))


def test_score_counts_distinct_wrong_options_under_the_root(mem):
    setup(mem, STRONG_AND_WEAK)
    f = {x.root: x for x in Diagnoser(mem).diagnose("S1").findings}
    assert (f["A"].score, f["B"].score) == (6, 2)


def test_default_still_reports_every_likely_root(mem):
    setup(mem, STRONG_AND_WEAK)
    assert Diagnoser(mem).diagnose("S1").likely_roots == ["A", "B"]


def test_rank_top_keeps_the_strongest_root_and_marks_the_rest_weaker(mem):
    setup(mem, STRONG_AND_WEAK)
    d = Diagnoser(mem, rank="top").diagnose("S1")
    assert d.likely_roots == ["A"]
    assert [(f.root, f.result) for f in d.findings] == [("A", LIKELY), ("B", WEAKER)]
    assert d.findings[1].followup is None and not d.findings[1].check_by_hand


def test_rank_top_breaks_ties_by_id_and_close_keeps_both(mem):
    setup(mem, {"A1": "B", "A2": "C", "B1": "B", "B2": "C"})       # equal evidence on A and B
    assert Diagnoser(mem, rank="top").diagnose("S1").likely_roots == ["A"]
    assert Diagnoser(mem, rank="close").diagnose("S1").likely_roots == ["A", "B"]


def test_rank_close_drops_a_much_weaker_root(mem):
    setup(mem, STRONG_AND_WEAK)
    assert Diagnoser(mem, rank="close").diagnose("S1").likely_roots == ["A"]


def test_unknown_rank_is_refused(mem):
    with pytest.raises(ValueError):
        Diagnoser(mem, rank="best")


def test_report_lists_weaker_roots_without_a_reteach_action(mem):
    from rootgap.report import format_diagnosis
    setup(mem, STRONG_AND_WEAK)
    text = format_diagnosis(Diagnoser(mem, rank="top").diagnose("S1"))
    assert "Weaker possible root" in text and "Skill B (B)" in text


def test_baseline_can_use_the_ranked_rule(fractions_db):
    from rootgap.baseline import run_baseline
    plain = run_baseline(fractions_db, seed=1, per_root=2)
    ranked = run_baseline(fractions_db, seed=1, per_root=2, rank="top")
    assert ranked.rank == "top" and plain.rank == "all"
    assert ranked.base == plain.base                     # the simple method does not change
    assert ranked.ours["found"] >= plain.ours["found"] - 2


def test_cli_accepts_rank(fractions_db, tmp_path, capsys):
    from rootgap.cli import main
    from rootgap import db as rdb
    path = str(tmp_path / "s.rl")
    d = rdb.open_db(path)
    from conftest import FRACTIONS, CLASS_DEMO
    from rootgap.pack import load_pack as lp, read_pack
    lp(d, read_pack(FRACTIONS))
    d.close()
    main(["answers", CLASS_DEMO, "--db", path])
    main(["diagnose", "S001", "--db", path, "--rank", "top"])
    assert "S001" in capsys.readouterr().out
