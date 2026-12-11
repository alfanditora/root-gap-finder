import pytest

from conftest import CLASS_DEMO, FRACTIONS
from rootgap.cli import main


@pytest.fixture
def store(tmp_path):
    path = str(tmp_path / "t.rl")
    assert main(["load", FRACTIONS, "--db", path]) == 0
    assert main(["answers", CLASS_DEMO, "--db", path]) == 0
    return path


def run(capsys, *argv):
    code = main(list(argv))
    out = capsys.readouterr()
    return code, out.out, out.err


def test_load_reports_counts_and_runs_the_check(tmp_path, capsys):
    path = str(tmp_path / "x.rl")
    code, out, _ = run(capsys, "load", FRACTIONS, "--db", path)
    assert code == 0 and "12 skills" in out and "36 questions" in out
    code, out, _ = run(capsys, "check", "--db", path)
    assert code == 0 and "OK" in out


def test_load_refuses_a_broken_pack(tmp_path, capsys):
    bad = tmp_path / "bad"
    bad.mkdir()
    for name in ("skills", "requires", "misconceptions", "questions", "options"):
        src = open(f"{FRACTIONS}/{name}.csv", encoding="utf-8").read()
        if name == "requires":
            src += "F01,ZZ99\n"
        (bad / f"{name}.csv").write_text(src, encoding="utf-8")
    code, _, err = run(capsys, "load", str(bad), "--db", str(tmp_path / "y.rl"))
    assert code == 1 and "ZZ99" in err


def test_check_fails_on_a_loop(tmp_path, capsys):
    bad = tmp_path / "loop"
    bad.mkdir()
    for name in ("skills", "requires", "misconceptions", "questions", "options"):
        src = open(f"{FRACTIONS}/{name}.csv", encoding="utf-8").read()
        if name == "requires":
            src += "F01,F02\n"        # F02 already requires F01
        (bad / f"{name}.csv").write_text(src, encoding="utf-8")
    path = str(tmp_path / "loop.rl")
    assert main(["load", str(bad), "--db", path]) == 0
    code, out, _ = run(capsys, "check", "--db", path)
    assert code == 1 and "loop" in out.lower() and "F01" in out


def test_check_with_pack_folder_reports_dangling(tmp_path, capsys):
    code, out, _ = run(capsys, "check", "--pack", FRACTIONS)
    assert code == 0 and "OK" in out


def test_diagnose_shows_likely_gap_and_evidence(store, capsys):
    code, out, _ = run(capsys, "diagnose", "S001", "--db", store)
    assert code == 0
    assert "Likely gap" in out and "F10" in out
    assert "Adds the numerators and adds the denominators" in out      # misconception text
    assert "F10Q1" in out and "chose B" in out


def test_diagnose_deep_gap_shows_the_path(store, capsys):
    _, out, _ = run(capsys, "diagnose", "S002", "--db", store)
    assert "Likely gap" in out and "Equivalent fractions (F04)" in out
    assert "F10 > F04" in out                                            # path from the higher skill to the root


def test_diagnose_not_sure_gives_a_follow_up(store, capsys):
    _, out, _ = run(capsys, "diagnose", "S005", "--db", store)
    assert "Not sure yet" in out and "Likely gap" not in out
    assert "F04Q1" in out


def test_diagnose_no_gap_and_no_answers(store, capsys):
    _, out, _ = run(capsys, "diagnose", "S004", "--db", store)
    assert "No gap found" in out
    _, out, _ = run(capsys, "diagnose", "NOBODY", "--db", store)
    assert "Not enough answers" in out


def test_next_question(store, capsys):
    _, out, _ = run(capsys, "next", "S005", "--db", store)
    assert "F04Q1" in out and "Which fraction is equal to 1/2?" in out
    _, out, _ = run(capsys, "next", "S001", "--db", store)
    assert "No follow-up needed" in out


def test_groups_print_actions_and_the_not_sure_list(store, capsys):
    code, out, _ = run(capsys, "groups", "--db", store)
    assert code == 0
    assert "Reteach Add and subtract fractions, different denominators (F10) to these 2 students: S001, S010" in out
    assert "Not sure yet" in out and "S005" in out and "F04Q1" in out
    reteach_part = out.split("Not sure yet")[0]
    assert "S005" not in reteach_part and "S009" not in reteach_part


def test_missing_store_is_a_clear_error(tmp_path, capsys):
    code, _, err = run(capsys, "groups", "--db", str(tmp_path / "nope.rl"))
    assert code == 1 and "rootgap load" in err


def test_bad_answers_file_is_a_clear_error(tmp_path, capsys):
    path = str(tmp_path / "z.rl")
    main(["load", FRACTIONS, "--db", path])
    bad = tmp_path / "a.csv"
    bad.write_text("student_code,question_id,label\nBudi Santoso,F01Q1,A\n", encoding="utf-8")
    code, _, err = run(capsys, "answers", str(bad), "--db", path)
    assert code == 1 and "codes, not names" in err


def test_serve_only_listens_on_this_computer(store, capsys):
    code, _, err = run(capsys, "serve", "--db", store, "--host", "0.0.0.0")
    assert code == 1 and "127.0.0.1" in err


def test_serve_needs_a_store(tmp_path, capsys):
    code, _, err = run(capsys, "serve", "--db", str(tmp_path / "none.rl"))
    assert code == 1 and "rootgap load" in err


def test_serve_starts_the_server_and_stops_cleanly(store, capsys, monkeypatch):
    calls = {}

    class Fake:
        server_address = ("127.0.0.1", 8123)

        def serve_forever(self):
            calls["served"] = True
            raise KeyboardInterrupt

        def server_close(self):
            calls["closed"] = True

    monkeypatch.setattr("rootgap.cli.make_server", lambda db, host, port, session: (calls.update(host=host, port=port), Fake())[1])
    code, out, _ = run(capsys, "serve", "--db", store, "--port", "8123")
    assert code == 0 and calls == {"host": "127.0.0.1", "port": 8123, "served": True, "closed": True}
    assert "http://127.0.0.1:8123" in out
