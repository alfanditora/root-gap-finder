"""Command line: rootgap load | check | answers | diagnose | next | groups | ..."""
import argparse
import os
import sys

from . import db as rdb
from .baseline import format_baseline, run_baseline
from .followup import CAVEAT, QUIZZES, average, format_followups, run_followup_study
from .check import check_anchors, check_db, check_pack, check_pack_folder
from .diagnose import Diagnoser, RANKS
from .groups import class_view
from .pack import AnswerError, PackError, export_pack, load_answers, load_pack, read_answers, read_pack
from .report import format_context, format_diagnosis, format_next, format_search, format_view
from .plan import build_plan, format_plan, plan_csv, plan_html
from .eedi import EediError, confirmed_links, format_links, load_eedi, read_eedi, suggest_links, write_links
from .quiz import QuizError, add_quiz, format_coverage, format_suggestions, read_quiz, suggest, suggested_csv
from .retest import _names, compare, format_retest
from .search import search, skill_context
from .web import make_server

DEFAULT_DB = os.path.join("data", "fractions.rl")


class CliError(Exception):
    pass


def _open_read(path):
    if path != ":memory:" and not os.path.exists(path):
        raise CliError(f"No store at {path}. Run: rootgap load packs/fractions --db {path}")
    return rdb.open_db(path, read_only=path != ":memory:")


def _problems_text(problems):
    return "\n".join(f"- [{p.kind}] {p.message}" for p in problems)


def cmd_load(a):
    pack = read_pack(a.pack)
    db = rdb.open_db(a.db)
    try:
        load_pack(db, pack)
        problems = check_db(db)
    finally:
        db.close()
    print(f"Loaded {len(pack.skills)} skills, {len(pack.questions)} questions, "
          f"{len(pack.options)} options, {len(pack.misconceptions)} misconceptions into {a.db}")
    if problems:
        print("Pack check found problems:\n" + _problems_text(problems))
    return 0


def cmd_check(a):
    problems = []
    if a.pack:
        pack = read_pack(a.pack)
        problems += check_pack_folder(a.pack)
    else:
        db = _open_read(a.db)
        try:
            pack = export_pack(db)
            problems += check_pack(pack) + check_db(db)
        finally:
            db.close()
    warnings = check_anchors(pack)
    if problems:
        print("Pack check found problems:\n" + _problems_text(problems + warnings))
        return 1
    print("Pack check: OK (no loops, every skill has a question, every question has one correct option)")
    if warnings:
        print("Warnings (not errors):\n" + _problems_text(warnings))
    return 0


def cmd_answers(a):
    rows = read_answers(a.file)
    db = rdb.open_db(a.db)
    try:
        n = load_answers(db, rows, session=a.session)
        students = len({r["student_code"] for r in rows})
    finally:
        db.close()
    print(f"Loaded {n} answers for {students} students (session {a.session}) into {a.db}")
    return 0


def cmd_diagnose(a):
    db = _open_read(a.db)
    try:
        print(format_diagnosis(Diagnoser(db, a.session, a.rank).diagnose(a.student)))
    finally:
        db.close()
    return 0


def cmd_next(a):
    db = _open_read(a.db)
    try:
        print(format_next(Diagnoser(db, a.session, a.rank).diagnose(a.student)))
    finally:
        db.close()
    return 0


def cmd_groups(a):
    db = _open_read(a.db)
    try:
        print(format_view(class_view(db, a.session)))
    finally:
        db.close()
    return 0


def cmd_plan(a):
    db = _open_read(a.db)
    try:
        try:
            p = build_plan(db, a.class_name, a.session)
        except ValueError as e:
            raise CliError(str(e))
    finally:
        db.close()
    print(format_plan(p))
    for path, text in ((a.html, plan_html(p) if a.html else ""), (a.csv, plan_csv(p) if a.csv else "")):
        if path:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(text)
            print(f"Saved {path}")
    return 0


def cmd_retest(a):
    db = _open_read(a.db)
    try:
        try:
            changes = compare(db, a.before, a.after, a.class_name)
        except ValueError as e:
            raise CliError(str(e))
        print(format_retest(changes, a.before, a.after, _names(db)))
    finally:
        db.close()
    return 0


def cmd_quiz(a):
    rows = read_quiz(a.file)
    if a.action == "suggest":
        db = _open_read(a.db)
        try:
            results = suggest(db, rows)
        finally:
            db.close()
        print(format_suggestions(results))
        out = a.out or os.path.splitext(a.file)[0] + "_checked.csv"
        with open(out, "w", encoding="utf-8", newline="") as f:
            f.write(suggested_csv(rows, results))
        print(f"\nSaved {out} with skill_id filled from the first suggestion (empty when there was none).")
        print("Check every skill_id yourself, change any that are wrong, then run: "
              f"rootgap quiz add {out} --name {a.name or 'my_quiz'} --db {a.db}")
        return 0
    if not a.name:
        raise CliError("quiz add needs --name (for example --name ulangan1)")
    db = rdb.open_db(a.db)
    try:
        cov = add_quiz(db, rows, a.name)
        names = {r["id"]: r["n"] for r in rdb.run(db, "MATCH (s:Skill) RETURN s.id AS id, s.name_en AS n")}
    finally:
        db.close()
    print(format_coverage(cov, names))
    return 0


def cmd_eedi(a):
    if a.action == "links":
        print(format_links(confirmed_links(a.file), confirmed_only=True))
        return 0
    if a.action == "load":
        if not a.file:
            raise CliError("eedi load needs the filtered CSV, e.g. reference/eedi/eedi_fractions_decimals.csv")
        rows = read_eedi(a.file)
        db = rdb.open_db(a.db)
        try:
            load_eedi(db, rows)
        finally:
            db.close()
        print(f"Loaded {len({r['MisconceptionId'] for r in rows})} Eedi misconceptions into {a.db}")
        return 0
    if not a.pack:
        raise CliError("eedi suggest needs --pack, e.g. --pack packs/fractions")
    db = _open_read(a.db)
    try:
        links = suggest_links(db, read_pack(a.pack))
    finally:
        db.close()
    print(format_links(links))
    out = a.out or os.path.join(a.pack, "eedi_links.csv")
    write_links(links, out)
    print(f"\nSaved {out}. These are full-text matches, not checked: set confirmed to yes only for links you checked.")
    return 0


def cmd_search(a):
    db = _open_read(a.db)
    try:
        result = search(db, a.text)
        if a.pick is None:
            print(format_search(a.text, result))
            return 0
        if not 1 <= a.pick <= len(result.suggestions):
            raise CliError(f"--pick must be a number from 1 to {len(result.suggestions)} (the suggestions above)"
                           if result.suggestions else "--pick: there is no suggestion to pick")
        print(format_context(skill_context(db, result.suggestions[a.pick - 1].skill_id)))
    finally:
        db.close()
    return 0


def cmd_baseline(a):
    db = _open_read(a.db)
    try:
        if a.followups is not None:
            if not 0 <= a.followups <= 12 or a.seeds < 1:
                raise CliError("--followups must be 0 to 12 and --seeds at least 1")
            print("Do follow-up questions help? Root Gap Finder vs the obvious method, on made-up students.\n")
            for quiz in QUIZZES:
                reports = [run_followup_study(db, seed, a.per_root, quiz, a.followups, a.rank)
                           for seed in range(a.seed, a.seed + a.seeds)]
                print(format_followups(average(reports) if a.seeds > 1 else reports[0]) + "\n")
            print(CAVEAT)
            return 0
        print(format_baseline(run_baseline(db, a.seed, a.per_root, a.rank)))
    finally:
        db.close()
    return 0


def cmd_serve(a):
    if a.host not in ("127.0.0.1", "localhost", "::1"):
        raise CliError("serve only listens on this computer (127.0.0.1): student answers must not be sent over a network.")
    if a.db != ":memory:" and not os.path.exists(a.db):
        raise CliError(f"No store at {a.db}. Run: rootgap load packs/fractions --db {a.db}")
    db = rdb.open_db(a.db)          # one writer, one thread: this one
    server = make_server(db, a.host, a.port, a.session)
    if getattr(server, "app", None):
        server.app.store_name = a.db.replace("\\", "/")    # shown in "How Relate found this"
    print(f"Root Gap Finder is running at http://{server.server_address[0]}:{server.server_address[1]}  (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
        db.close()
    return 0


RANK_HELP = ("all: every likely root (default); top: only the likely root with the most evidence, others 'weaker'; "
             "close: top, plus a second one with at least 80%% of its evidence")


def build_parser():
    p = argparse.ArgumentParser(prog="rootgap", description="Find the earlier skill to reteach first.")
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, fn, help_):
        s = sub.add_parser(name, help=help_)
        s.add_argument("--db", default=DEFAULT_DB, help=f"Relate store (default {DEFAULT_DB})")
        s.set_defaults(fn=fn)
        return s

    s = add("load", cmd_load, "load a skill pack folder into the store")
    s.add_argument("pack")
    s = add("check", cmd_check, "check the pack: loops, questions, correct options, dangling ids")
    s.add_argument("--pack", help="check a pack folder instead of the store")
    s = add("answers", cmd_answers, "load class answers from a CSV")
    s.add_argument("file")
    s.add_argument("--session", default="default")
    for name, fn, h in [("diagnose", cmd_diagnose, "likely root gap, with evidence"),
                        ("next", cmd_next, "the follow-up question to ask")]:
        s = add(name, fn, h)
        s.add_argument("student", help="student code")
        s.add_argument("--session", default="default")
        s.add_argument("--rank", choices=RANKS, default="all", help=RANK_HELP)
    s = add("search", cmd_search, "suggest skills for a question you typed")
    s.add_argument("text", help="the question, in quotes")
    s.add_argument("--pick", type=int, help="confirm suggestion N")
    s = add("baseline", cmd_baseline, "compare with the 'most wrong answers' method on made-up students")
    s.add_argument("--seed", type=int, default=1)
    s.add_argument("--per-root", type=int, default=20, help="made-up students per planted root (default 20)")
    s.add_argument("--followups", type=int, help="also compare when each method may ask up to N extra questions")
    s.add_argument("--seeds", type=int, default=1, help="with --followups: average seeds SEED .. SEED+K-1 (default 1)")
    s.add_argument("--rank", choices=RANKS, default="all", help=RANK_HELP)
    s = add("serve", cmd_serve, "local web page: enter answers, see diagnosis and groups")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8000)
    s.add_argument("--session", default="default")
    s = add("plan", cmd_plan, "reteach plan for one class: groups by skill, not sure yet, no gap found")
    s.add_argument("--class", dest="class_name", required=True, help="class name, e.g. 6A")
    s.add_argument("--html", help="also save a printable HTML page here")
    s.add_argument("--csv", help="also save a CSV (student codes only) here")
    s.add_argument("--session", default="default")
    s = add("quiz", cmd_quiz, "your own quiz: suggest a skill per question, then add it after you check them")
    s.add_argument("action", choices=["suggest", "add"])
    s.add_argument("file", help="quiz CSV: question_id,text,option_a..option_d,correct[,skill_id]")
    s.add_argument("--name", help="quiz name (needed for add)")
    s.add_argument("--out", help="suggest: where to save the CSV to check (default <file>_checked.csv)")
    s = add("eedi", cmd_eedi, "Eedi Misconceptions Graph reference layer (separate store)")
    s.add_argument("action", choices=["load", "suggest", "links"])
    s.add_argument("file", nargs="?", help="load: filtered Eedi CSV; links: a links CSV")
    s.add_argument("--pack", help="suggest: pack folder whose misconceptions to match")
    s.add_argument("--out", help="suggest: where to save candidate links (default <pack>/eedi_links.csv)")
    s = add("retest", cmd_retest, "after reteaching: roots cleared, remaining and new")
    s.add_argument("--after", required=True, help="session of the retest answers (load them with answers --session)")
    s.add_argument("--before", default="default", help="session of the first quiz (default: default)")
    s.add_argument("--class", dest="class_name", help="only this class, e.g. 6A")
    s = add("groups", cmd_groups, "class groups with a teacher action")
    s.add_argument("--session", default="default")
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (CliError, PackError, AnswerError, QuizError, EediError, FileNotFoundError) as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
