"""Web page tests: call the request handler directly, then once over a real socket."""
import threading
import urllib.error
import urllib.request

import pytest

from conftest import CLASS_DEMO, FRACTIONS
from rootgap import db as rdb
from rootgap.diagnose import Diagnoser
from rootgap.pack import load_answers, load_pack, read_answers, read_pack
from rootgap.web import App, make_server

BANNED = ["weak student", "failed", "lazy", "slow learner", "bad at", "stupid"]


@pytest.fixture
def app(mem):
    load_pack(mem, read_pack(FRACTIONS))
    load_answers(mem, read_answers(CLASS_DEMO))
    return App(mem)


def get(app, path, query=None):
    r = app.handle("GET", path, query or {}, {}, {})
    return r.status, r.body.decode("utf-8"), r


def post(app, path, form, headers=None):
    r = app.handle("POST", path, {}, form, headers or {})
    return r.status, r.body.decode("utf-8"), r


def test_home_shows_groups_actions_and_not_sure(app):
    status, html, _ = get(app, "/")
    assert status == 200
    assert "Reteach Add and subtract fractions, different denominators (F10) to these 2 students: S001, S010" in html
    assert 'href="/student/S001"' in html
    assert "Not sure yet" in html
    reteach, _, rest = html.partition("Not sure yet")
    assert "S005" not in reteach and "S005" in rest
    assert "unreviewed draft" in html.lower()


def test_student_page_shows_likely_gap_and_evidence(app):
    status, html, _ = get(app, "/student/S002")
    assert status == 200
    assert "Likely gap" in html and "Equivalent fractions" in html
    assert "Adds the same number to the numerator" in html
    assert "F10 &gt; F04" in html                       # path, HTML-escaped


def test_student_page_not_sure_shows_follow_up(app):
    _, html, _ = get(app, "/student/S005")
    assert "Not sure yet" in html and "Likely gap" not in html
    assert "Which fraction is equal to 1/2?" in html


def test_student_page_no_gap_and_no_answers(app):
    assert "No gap found" in get(app, "/student/S004")[1]
    assert "Not enough answers" in get(app, "/student/NOBODY")[1]


def test_bad_student_code_in_the_url_is_refused(app):
    status, html, _ = get(app, "/student/a%20b")
    assert status == 400 and "codes, not names" in html


def test_unknown_page_is_404(app):
    assert get(app, "/nope")[0] == 404


def test_enter_form_lists_every_question_with_options(app):
    status, html, _ = get(app, "/enter")
    assert status == 200
    assert html.count('type="radio"') == 144
    assert 'name="q_F10Q1"' in html and "codes, not names" in html.lower()


def test_posting_answers_saves_them_and_redirects(app):
    form = {"student": ["S050"], "q_F10Q1": ["B"], "q_F10Q2": ["B"], "q_F10Q3": ["B"]}
    status, _, r = post(app, "/enter", form)
    assert status == 303 and r.headers["Location"] == "/student/S050"
    d = Diagnoser(app.db).diagnose("S050")
    assert d.outcome == "findings" and d.findings[0].root == "F10"


def test_posting_bad_answers_gives_a_clear_error(app):
    status, html, _ = post(app, "/enter", {"student": ["Budi Santoso"], "q_F10Q1": ["B"]})
    assert status == 400 and "codes, not names" in html
    status, html, _ = post(app, "/enter", {"student": ["S051"]})
    assert status == 400 and "at least one answer" in html
    status, html, _ = post(app, "/enter", {"student": ["S051"], "q_F10Q1": ["Z"]})
    assert status == 400 and "F10Q1" in html
    assert Diagnoser(app.db).diagnose("S051").outcome == "no_answers"


def test_import_csv_text(app):
    csv_text = "student_code,question_id,label\nS060,F09Q1,B\nS060,F09Q2,D\n"
    status, _, r = post(app, "/import", {"csv": [csv_text]})
    assert status == 303 and r.headers["Location"] == "/"
    assert Diagnoser(app.db).diagnose("S060").answered == 2
    status, html, _ = post(app, "/import", {"csv": ["wrong,header\n1,2\n"]})
    assert status == 400


def test_search_page_suggests_and_confirms(app):
    _, html, _ = get(app, "/search", {"q": ["1/2 + 1/3"]})
    assert 'href="/skill/F10"' in html
    _, html, _ = get(app, "/skill/F10")
    assert "Add and subtract fractions, different denominators" in html
    assert "F10Q1" in html and "Earlier skills to check" in html


def test_search_junk_shows_the_full_list(app):
    status, html, _ = get(app, "/search", {"q": ["(1/2)!"]})
    assert status == 200 and "No suggestion" in html and 'href="/skill/F12"' in html


def test_user_text_is_escaped(app):
    _, html, _ = get(app, "/search", {"q": ["<script>alert(1)</script>"]})
    assert "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html


def test_pages_never_label_a_student(app):
    for path in ("/", "/student/S001", "/student/S005", "/student/S004", "/enter", "/search"):
        html = get(app, path)[1].lower()
        assert not any(w in html for w in BANNED), path


def test_post_from_another_site_is_refused(app):
    form = {"student": ["S070"], "q_F10Q1": ["B"]}
    status, _, _ = post(app, "/enter", form, headers={"Origin": "http://evil.example", "Host": "127.0.0.1:8000"})
    assert status == 403
    status, _, _ = post(app, "/enter", form, headers={"Origin": "http://127.0.0.1:8000", "Host": "127.0.0.1:8000"})
    assert status == 303


def test_over_a_real_socket(tmp_path):
    path = str(tmp_path / "w.rl")
    setup = rdb.open_db(path)
    load_pack(setup, read_pack(FRACTIONS))
    load_answers(setup, read_answers(CLASS_DEMO))
    setup.close()
    info = {}
    ready = threading.Event()

    def serve():                                   # the connection lives on this one thread
        db = rdb.open_db(path)
        srv = make_server(db, "127.0.0.1", 0)
        info["port"], info["host"] = srv.server_address[1], srv.server_address[0]
        ready.set()
        for _ in range(2):
            srv.handle_request()
        srv.server_close()
        db.close()

    t = threading.Thread(target=serve)
    t.start()
    assert ready.wait(10)
    assert info["host"] == "127.0.0.1"
    base = f"http://127.0.0.1:{info['port']}"
    assert "Root Gap Finder" in urllib.request.urlopen(base + "/").read().decode()
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(base + "/missing")
    assert e.value.code == 404
    t.join(10)
