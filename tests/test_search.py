import pytest

from rootgap.cli import main
from rootgap.search import normalize, search, skill_context
from conftest import CLASS_DEMO, FRACTIONS


def top(db, text):
    r = search(db, text)
    return [s.skill_id for s in r.suggestions]


# ---- the plain-word step (what is sent to the index) ----

def test_plus_between_fractions_becomes_words():
    w = normalize("1/2 + 1/3").words
    assert {"add", "subtract", "different", "denominator"} <= set(w)


def test_same_denominators_are_noticed():
    w = normalize("2/9 + 4/9").words
    assert "same" in w and "different" not in w


def test_times_sign_and_letter_x_both_mean_multiply():
    for text in ("3/5 × 4", "3/5 x 4", "3/5 * 4"):
        w = normalize(text).words
        assert {"multiply", "whole", "number"} <= set(w), text


def test_hyphen_inside_a_word_is_not_a_minus():
    assert "subtract" not in normalize("lowest-terms of 10/15").words


@pytest.mark.parametrize("text", ["", "???", "(1/2)!", "   ", "+ - ( ) :", "1/2", "12345"])
def test_nothing_usable_gives_no_words(text):
    assert normalize(text).words == []


def test_only_letters_reach_the_index():
    for text in ["1/2 + 1/3", "a AND", "(a", "-add", "a:b", "x*y", "OR NOT"]:
        for w in normalize(text).words:
            assert w.isalpha() and w == w.lower()
            assert w not in ("and", "or", "not")


# ---- searching the loaded pack ----

@pytest.mark.parametrize("text,expected", [
    ("1/2 + 1/3", "F10"),
    ("2/9 + 4/9", "F09"),
    ("3/5 × 4", "F12"),
    ("simplify 10/15", "F06"),
    ("3/4 - 1/8", "F10"),
    ("5/9 - 2/9", "F09"),
    ("which is bigger, 3/7 or 5/7?", "F07"),
    ("which is bigger, 3/4 or 2/3?", "F08"),
    ("what is the lowest common multiple of 4 and 6", "F05"),
    ("write 7/4 as a mixed number", "F11"),
])
def test_known_questions_find_the_expected_skill_first(fractions_db, text, expected):
    assert top(fractions_db, text)[0] == expected


@pytest.mark.parametrize("text,expected", [
    ("jumlah 1/4 dan 1/2", "F10"),
    ("5/9 kurang 2/9", "F09"),
    ("2/3 kali 5", "F12"),
    ("lebih besar 3/4 atau 2/3", "F08"),
    ("sederhanakan 6/8", "F06"),
])
def test_indonesian_words(fractions_db, text, expected):
    assert top(fractions_db, text)[0] == expected


@pytest.mark.parametrize("text", ["(1/2)!", "???", "", "1/2", "zzzzqqq"])
def test_junk_gives_no_error_and_no_suggestion(fractions_db, text):
    r = search(fractions_db, text)
    assert r.suggestions == []
    assert r.show_all is True
    assert len(r.all_skills) == 12


def test_at_most_three_suggestions_best_first(fractions_db):
    r = search(fractions_db, "add subtract compare fractions")
    assert 1 <= len(r.suggestions) <= 3
    scores = [s.score for s in r.suggestions]
    assert scores == sorted(scores, reverse=True)
    assert r.show_all is False


def test_search_never_raises_on_odd_text(fractions_db):
    for text in ["a AND", "(a", "-add", "a:b", "x*y", "OR NOT", "\\", "\"quoted", "'", "{}", "ü漢字", "1/0", "0/0 + 0/0"]:
        search(fractions_db, text)


def test_confirming_a_skill_shows_earlier_skills_and_quiz_questions(fractions_db):
    ctx = skill_context(fractions_db, "F10")
    assert ctx.name == "Add and subtract fractions, different denominators"
    assert {p["id"] for p in ctx.earlier} == {"F09", "F04", "F05", "F01", "F02", "F03"}
    assert [p["id"] for p in ctx.earlier][:3] == ["F04", "F05", "F09"]        # direct prerequisites first
    assert [q["id"] for q in ctx.questions] == ["F10Q1", "F10Q2", "F10Q3"]
    assert skill_context(fractions_db, "NOPE") is None


# ---- through the command line ----

@pytest.fixture
def store(tmp_path):
    path = str(tmp_path / "s.rl")
    assert main(["load", FRACTIONS, "--db", path]) == 0
    return path


def test_cli_search_lists_suggestions(store, capsys):
    assert main(["search", "1/2 + 1/3", "--db", store]) == 0
    out = capsys.readouterr().out
    assert "1. F10" in out and "Is this the skill?" in out


def test_cli_search_pick_confirms_one(store, capsys):
    assert main(["search", "1/2 + 1/3", "--db", store, "--pick", "1"]) == 0
    out = capsys.readouterr().out
    assert "Confirmed: Add and subtract fractions, different denominators (F10)" in out
    assert "Earlier skills to check" in out and "F10Q1" in out


def test_cli_search_pick_out_of_range(store, capsys):
    assert main(["search", "1/2 + 1/3", "--db", store, "--pick", "9"]) == 1
    assert "pick" in capsys.readouterr().err.lower()


def test_cli_search_junk_shows_the_skill_list(store, capsys):
    assert main(["search", "(1/2)!", "--db", store]) == 0
    out = capsys.readouterr().out
    assert "No suggestion" in out and "F12" in out and "F01" in out
