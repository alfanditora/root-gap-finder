"""A small local web page: enter answers, see the diagnosis and the class groups.

Standard library only, single-threaded (a Relate connection must stay on one thread, and there is one writer).
It listens on 127.0.0.1 only. The handler logic lives in App.handle so tests can call it without a socket.
"""
import csv
import html
import os
import re
import io
from dataclasses import dataclass, field
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from . import db as rdb
from .diagnose import LIKELY, Diagnoser
from .groups import class_view
from .pack import CLASS_NAME, STUDENT_CODE, AnswerError, load_answers
from .diagnose import QUERIES
from .groups import class_codes
from .plan import PACKS_LINE, build_plan, class_names, individual_open, low_note_html, plan_body_html, plan_csv, split_groups
from .visual import FONT_STACK, MONO_STACK, PACKS, legend_html, map_svg, pack_of
from .quiz import QuizError, add_quiz, format_coverage, parse_quiz, suggest
from .retest import WORDS, _names, compare, sessions
from .search import list_skills
from .report import EVIDENCE_SHOWN, LOW_NOTE, STATUS_WORDS, group_evidence, source_note
from .search import search, skill_context

MAX_BODY = 1_000_000
CSP = "default-src 'none'; style-src 'unsafe-inline'; font-src 'self'; form-action 'self'; base-uri 'none'"
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "fonts")
FONT_FILES = {"inter-latin-wght-normal.woff2": "font/woff2"}     # served at /static/fonts/<name>; nothing else is


def esc(value):
    return html.escape(str(value), quote=True)


@dataclass
class Response:
    status: int
    body: bytes
    headers: dict = field(default_factory=dict)


CSS = """
@font-face{font-family:Inter;font-style:normal;font-weight:100 900;font-display:swap;src:url(/static/fonts/inter-latin-wght-normal.woff2) format('woff2')}
:root{--ink:#1f2933;--muted:#52606d;--line:#d9e2ec;--bg:#f5f7fa;--card:#fff;--accent:#0b6e4f;--soft:#e3f4ec;
--warn:#7a4f00;--warnbg:#fff4d6;--calm:#eef4fb;--calmline:#b9d0ea;--calmink:#1d4f7a;
--s1:.25rem;--s2:.5rem;--s3:.75rem;--s4:1rem;--s5:1.5rem;--s6:2rem;
--t-sm:.875rem;--t-base:1rem;--t-md:1.125rem;--t-lg:1.375rem;--t-xl:1.75rem;--r:10px}
*{box-sizing:border-box}body{margin:0;font-size:var(--t-base);line-height:1.5;font-family:FONTSTACK;color:var(--ink);background:var(--bg)}
header{background:#fff;border-bottom:1px solid var(--line)}
.wrap{max-width:76rem;margin:0 auto;padding:0 var(--s4)}
header .wrap{display:flex;gap:var(--s5);align-items:center;flex-wrap:wrap;min-height:3.5rem}
header strong{font-size:var(--t-md)}nav a{margin-right:var(--s4);color:var(--accent);font-weight:600;text-decoration:none}
nav a[aria-current]{text-decoration:underline;text-underline-offset:.35em}
nav a:hover,nav a:focus{text-decoration:underline}
main{padding:var(--s4) 0 var(--s6)}h1{font-size:var(--t-xl);line-height:1.25;margin:var(--s4) 0 var(--s1)}
h2{font-size:var(--t-lg);line-height:1.3;margin:var(--s6) 0 var(--s2)}h3{font-size:var(--t-base);margin:var(--s4) 0 var(--s2)}
h4{font-size:var(--t-sm);margin:var(--s3) 0 var(--s1)}
.lead{color:var(--muted);margin:var(--s1) 0 var(--s4);max-width:52rem}
.banner{background:var(--warnbg);color:var(--warn);border:1px solid #f0d28a;border-radius:8px;padding:var(--s2) var(--s3);margin:var(--s4) 0;font-size:var(--t-sm)}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:var(--s4);margin:var(--s3) 0}
.card.likely{border-left:6px solid var(--accent)}.card.unsure{border-left:6px solid #b7791f}.card.lowscore{border-left:6px solid #b7791f;background:#fff8e6}
details.individual{background:#fff;border:1px solid var(--line);border-radius:var(--r);padding:var(--s2) var(--s4);margin:var(--s4) 0}
details.individual>summary{color:var(--ink);font-size:var(--t-md)}
.action{font-weight:700;margin:0 0 var(--s2)}.tag{display:inline-block;background:var(--soft);color:var(--accent);border-radius:999px;padding:0 .6rem;font-size:var(--t-sm);font-weight:600}
.tag.sure{background:var(--warnbg);color:var(--warn)}
table{border-collapse:collapse;width:100%;background:#fff}th,td{border-bottom:1px solid var(--line);padding:.4rem .5rem;text-align:left;vertical-align:top;font-size:.95rem}
th{color:var(--muted);font-weight:600}ul{padding-left:1.2rem}li{margin:.15rem 0}
a{color:#0a5d8f}label{font-weight:600}input[type=text],input[type=search],textarea,select{padding:.5rem;border:1px solid #9fb3c8;border-radius:6px;font:inherit;background:#fff}
input[type=text],input[type=search],textarea{width:100%;max-width:34rem}
textarea{max-width:100%;min-height:7rem;font-family:MONOSTACK}
button,.btn{display:inline-block;background:var(--accent);color:#fff;border:0;border-radius:6px;padding:.55rem 1rem;font:inherit;font-weight:600;cursor:pointer;text-decoration:none}
.btn.secondary{background:#fff;color:var(--accent);border:2px solid var(--accent);padding:calc(.55rem - 2px) calc(1rem - 2px)}
button:focus,input:focus,textarea:focus,select:focus,a:focus{outline:3px solid #7cc4ff;outline-offset:2px}
fieldset{border:1px solid var(--line);border-radius:8px;margin:.6rem 0;background:#fff}legend{font-weight:600;padding:0 .4rem}
fieldset label{display:block;font-weight:400;padding:.15rem 0}.muted{color:var(--muted)}.err{background:#fde8e8;border:1px solid #f1aeae;color:#7a1f1f;border-radius:8px;padding:.6rem .8rem;margin:var(--s4) 0}
.cp{display:inline-block;vertical-align:middle;border:1px solid #9fb3c8;background:#fff;border-radius:999px;padding:0 .6rem;font-size:var(--t-sm);color:var(--muted);font-weight:600;white-space:nowrap}
details{margin:var(--s2) 0}summary{cursor:pointer;color:var(--muted);font-weight:600}
footer{color:var(--muted);font-size:var(--t-sm);padding:var(--s4) 0 var(--s6)}
.intro{background:#fff;border:1px solid var(--line);border-radius:var(--r);padding:var(--s5);margin:var(--s4) 0}
.intro p{max-width:52rem;margin:0 0 var(--s4)}.buttons{display:flex;gap:var(--s3);flex-wrap:wrap}
.picker{display:flex;gap:var(--s2);align-items:center;flex-wrap:wrap;margin:var(--s3) 0}
.summary{display:flex;gap:var(--s3);flex-wrap:wrap;margin:var(--s4) 0}
.summary span{background:#fff;border:1px solid var(--line);border-radius:var(--r);padding:var(--s2) var(--s4);color:var(--muted)}
.summary b{display:block;font-size:var(--t-xl);line-height:1.1;color:var(--ink)}
.links{display:flex;gap:var(--s4);flex-wrap:wrap;margin:var(--s2) 0 var(--s4);font-weight:600}
.group{background:#fff;border:1px solid var(--line);border-left:6px solid var(--accent);border-radius:var(--r);padding:var(--s3) var(--s5) var(--s4);margin:var(--s5) 0;break-inside:avoid}
.group h2{margin-top:.2rem;margin-bottom:var(--s2)}.kicker{margin:var(--s2) 0 0;color:var(--muted);font-size:var(--t-sm);font-weight:600;text-transform:uppercase;letter-spacing:.04em}
.group h3{color:var(--ink)}.diagram{overflow-x:auto;margin:var(--s2) 0}.diagram svg{display:block}
.chips{list-style:none;padding:0;margin:var(--s2) 0;display:flex;flex-wrap:wrap;gap:var(--s2)}
.chip{margin:0;background:#f0f4f8;border:1px solid var(--line);border-radius:6px;padding:.1rem .55rem;font-weight:700;font-family:MONOSTACK;font-size:var(--t-sm)}
.chip a{text-decoration:none}
.legend{list-style:none;padding:0;margin:var(--s2) 0;display:flex;flex-wrap:wrap;gap:var(--s2) var(--s4);font-size:var(--t-sm);color:var(--muted)}
.legend li{display:flex;align-items:center;gap:.35rem;margin:0}.sw{display:inline-block;width:1.1rem;height:.9rem;border:2px solid;border-radius:3px}
.how{background:#f8fafc;border:1px solid var(--line);border-radius:8px;padding:var(--s2) var(--s3);margin-top:var(--s4)}
.how pre{white-space:pre-wrap;word-break:break-word;background:#fff;border:1px solid var(--line);border-radius:6px;padding:var(--s2) var(--s3);font-size:.8rem;margin:var(--s1) 0 var(--s3)}
.how .feat{font-size:var(--t-sm);color:var(--muted);margin:0}
.notsure{background:var(--calm);border:1px solid var(--calmline);border-radius:var(--r);padding:var(--s2) var(--s5) var(--s4);margin:var(--s6) 0 var(--s4);break-inside:avoid}
.notsure h2{color:var(--calmink);margin-top:var(--s3)}.notsure ul{list-style:none;padding:0;margin:0}
.ns{background:#fff;border:1px solid var(--calmline);border-radius:8px;padding:var(--s2) var(--s3);margin:var(--s2) 0;break-inside:avoid}
.ns-who{font-weight:700}.ns-who .muted{font-weight:400}.ask{margin-top:var(--s1);font-size:var(--t-md)}
.ask-label{display:inline-block;background:var(--calmink);color:#fff;border-radius:4px;padding:0 .45rem;font-size:var(--t-sm);font-weight:700;margin-right:var(--s1)}
.nogap{background:#fff;border:1px solid var(--line);border-radius:var(--r);padding:var(--s2) var(--s4)}
.mapbox{background:#fff;border:1px solid var(--line);border-radius:var(--r);padding:var(--s3);overflow-x:auto}
.mapbox svg{display:block;margin:0 auto}.mapbox a:focus rect{stroke:#0a5d8f;stroke-width:3}
.heat{display:flex;align-items:center;gap:var(--s2);font-size:var(--t-sm);color:var(--muted);flex-wrap:wrap}
.heat i{display:inline-block;width:1.4rem;height:.9rem;border:1px solid #9fb3c8;border-radius:3px}
tr{break-inside:avoid}thead{display:table-header-group}.codes{font-weight:700}.note{background:var(--warnbg);border:1px solid #f0d28a;border-radius:8px;padding:var(--s2) var(--s3);margin:var(--s4) 0}
@media print{header,footer,.noprint,.how,.picker,.links{display:none}body{background:#fff;font-size:12px}main{padding:0}.wrap{max-width:none}
a{color:inherit;text-decoration:none}.group,.notsure,.intro{border-color:#999;margin:.6rem 0}.diagram{overflow:visible}
details.pathlist>summary,details.nogap>summary{color:var(--ink)}}
code,pre{font-family:MONOSTACK}
""".replace("FONTSTACK", FONT_STACK).replace("MONOSTACK", MONO_STACK)


def page(title, body, status=200, active=""):
    nav = "".join(f'<a href="{href}"{" aria-current=page" if key == active else ""}>{label}</a>'
                  for key, href, label in [("class", "/", "Class view"), ("plan", "/plan", "Reteach plan"),
                                           ("map", "/map", "Skill map"), ("enter", "/enter", "Enter answers"),
                                           ("retest", "/retest", "Retest"), ("quiz", "/quiz", "My own quiz"),
                                           ("search", "/search", "Find a skill")])
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} - Root Gap Finder</title><style>{CSS}</style></head><body>
<header><div class="wrap"><strong>Root Gap Finder</strong><nav>{nav}</nav></div></header>
<main class="wrap">{body}</main>
<footer class="wrap">{esc(PACKS_LINE)} Results are likely gaps to check, not labels for students. Use student codes, never names.
Made-up demo students.</footer></body></html>"""
    return Response(status, doc.encode("utf-8"), {"Content-Type": "text/html; charset=utf-8"})


def error_page(message, status=400, active=""):
    return page("Problem", f'<h1>Something to fix</h1><div class="err" role="alert">{esc(message)}</div>'
                           f'<p><a href="javascript:history.back()">Go back</a> or <a href="/">return to the class view</a>.</p>',
                status, active)


def redirect(location):
    return Response(303, b"", {"Location": location})


def curriculum_html(anchor_paths):
    return "".join('<br><span class="muted">Curriculum: ' + esc(c) + "</span>" for c in anchor_paths if c)


def source_html(e):
    note = source_note(e)
    if not note:
        return ""
    # No outside links on the page: a DOI is shown as text ("doi:10..."), so the source stays checkable offline.
    dois = re.findall(r"https?://(?:dx\.)?doi\.org/([^\s,;]+)", e.source_ref)
    doi = f" doi:{esc(dois[0])}" if dois else ""
    return f'<br><span class="muted">{esc(note)}{doi}</span>'


def student_link(code):
    return f'<a href="/student/{esc(code)}">{esc(code)}</a>'


DEFAULT_CLASS = "11A"


def skill_label(names, sid):
    """"Combine like terms (A02)": the name first, the code after."""
    return f"{names.get(sid, sid)} ({sid})"


class App:
    def __init__(self, db, session="default", store_name=":memory:"):
        self.db, self.session = db, session
        self.store_name = str(store_name).replace("\\", "/")

    def font(self, name):
        """The bundled Inter file, and nothing else: the name must be one of FONT_FILES (no paths)."""
        if name not in FONT_FILES:
            return error_page("No such page.", 404)
        with open(os.path.join(FONT_DIR, name), "rb") as f:
            return Response(200, f.read(), {"Content-Type": FONT_FILES[name], "Cache-Control": "max-age=86400"})

    def _pick_class(self, name):
        """(class name or None, error response or None). Empty name: 11A if the store has it, else the first class."""
        known = class_names(self.db)
        if not name:
            return (DEFAULT_CLASS if DEFAULT_CLASS in known else (known[0] if known else None)), None
        if not CLASS_NAME.match(name):
            return None, error_page("A class name has 1-12 letters, digits, '-' or '_', for example 11A.", 400)
        if name not in known:
            return None, error_page(f"No class {name!r} in this store. Classes: {', '.join(known) or 'none'}", 404)
        return name, None

    def _picker(self, action, current, extra=""):
        opts = "".join(f'<option value="{esc(c)}"{" selected" if c == current else ""}>Class {esc(c)}</option>'
                       for c in class_names(self.db))
        return (f'<form class="picker noprint" method="get" action="{action}"><label for="class">Class</label> '
                f'<select id="class" name="class">{opts}</select>{extra}<button type="submit">Show</button></form>')

    def how_html(self):
        """'How Relate found this': the real query strings from diagnose.py, the store, and live node/relationship counts."""
        nodes = rdb.run(self.db, "MATCH (n) RETURN count(n) AS n")[0]["n"]
        rels = rdb.run(self.db, "MATCH ()-[r]->() RETURN count(r) AS n")[0]["n"]
        store = "an in-memory store" if self.store_name == ":memory:" else f"<code>{esc(self.store_name)}</code>"
        parts = [f'<details class="how"><summary>How Relate found this</summary>'
                 f"<p>Relate store {store}: {nodes:,} nodes and {rels:,} relationships right now (counted live). "
                 "These are the Cypher queries in <code>rootgap/diagnose.py</code> that put each student in this group, "
                 "run once per student.</p>"]
        for q in QUERIES.values():
            parts.append(f'<h4>{esc(q["title"])}</h4><p class="feat">Relate features: {esc(", ".join(q["features"]))}</p>'
                         f'<pre><code>{esc(q["cypher"])}</code></pre>')
        parts.append("</details>")
        return "".join(parts)

    # ------------------------------------------------------------------ routing
    def handle(self, method, path, query, form, headers):
        try:
            if method == "POST":
                origin, host = headers.get("Origin"), headers.get("Host")
                if origin and urlparse(origin).netloc != host:
                    return error_page("This form was sent from another site, so it was refused.", 403)
                if path == "/enter":
                    return self.post_enter(form)
                if path == "/import":
                    return self.post_import(form)
                if path == "/quiz":
                    return self.post_quiz(form)
                if path == "/quiz/add":
                    return self.post_quiz_add(form)
                return error_page("No such page.", 404)
            if method != "GET":
                return error_page("Method not allowed.", 405)
            if path.startswith("/static/fonts/"):
                return self.font(path[len("/static/fonts/"):])
            if path == "/":
                return self.home((query.get("class") or [""])[0])
            if path == "/map":
                return self.map_page((query.get("class") or [""])[0], bool((query.get("all") or [""])[0]))
            if path == "/enter":
                return self.enter_form(query.get("pack") or ())
            if path == "/plan":
                return self.plan_page((query.get("class") or [""])[0])
            if path == "/quiz":
                return self.quiz_form()
            if path == "/retest":
                return self.retest_page(*((query.get(k) or [""])[0] for k in ("after", "before", "class")))
            if path == "/plan.csv":
                return self.plan_download((query.get("class") or [""])[0])
            if path == "/search":
                return self.search_page((query.get("q") or [""])[0])
            if path.startswith("/student/"):
                return self.student(path[len("/student/"):])
            if path.startswith("/skill/"):
                return self.skill(path[len("/skill/"):])
            return error_page("No such page.", 404)
        except (AnswerError, QuizError) as e:
            return error_page(str(e))

    # ------------------------------------------------------------------ pages
    def home(self, name=""):
        cls, err = self._pick_class(name)
        if err:
            return err
        v = class_view(self.db, self.session, cls)
        names = Diagnoser(self.db, self.session).names
        out = ['<section class="intro noprint"><h1>Which earlier skill should I reteach first?</h1>'
               "<p>Root Gap Finder reads each student's wrong answers on a short multiple-choice quiz. Every wrong option "
               "points to a known misconception, and the skill map in a Relate graph says which skills need which earlier "
               "skills. Following those links down, it finds the earliest skill that looks weak: the likely root gap. It "
               "groups students by that skill and shows the evidence path, so you can check the reasoning yourself.</p>"
               '<div class="buttons"><a class="btn" href="/plan?class=11A">Open demo class 11A</a>'
               '<a class="btn secondary" href="/plan?class=6A">Open class 6A</a></div></section>']
        if cls:
            p = build_plan(self.db, cls, self.session)
            total = len({c for g in p.groups for c in g.students} | {n.student for n in p.not_sure}
                        | set(p.no_gap) | set(p.no_answers))
            unsure = len({n.student for n in p.not_sure})
            out.append(f'<h2 id="class">Class view - Class {esc(cls)}</h2>' + self._picker("/", cls)
                       + f'<div class="summary"><span><b>{total}</b> students</span><span><b>{len(p.groups)}</b> reteach groups</span>'
                       f'<span><b>{unsure}</b> not sure yet</span><span><b>{len(p.no_gap)}</b> no gap found</span></div>'
                       f'<p class="links noprint"><a href="/plan?class={esc(cls)}">Reteach plan with evidence diagrams</a>'
                       f'<a href="/map?class={esc(cls)}">Class skill map</a></p>')
        else:
            out.append('<h2 id="class">Class view</h2><p class="lead">Which earlier skill to reteach first, from the answers entered so far.</p>')
        if not v.students:
            out.append('<div class="card">No answers yet. <a href="/enter">Enter a student\'s answers</a> or paste a CSV below.</div>')
        if v.very_low:
            out.append(low_note_html(v.very_low, student_link))
        if v.groups:
            out.append("<h2>Reteach groups</h2>")
            shared, single = split_groups(v.groups)

            def card(g):
                rows = "".join(f"<li>{student_link(c)} <span class=\"muted\">- {esc(g.reasons[c])}</span></li>" for c in g.students)
                return f'<div class="card likely"><p class="action">{esc(g.action)}</p><ul>{rows}</ul></div>'
            out += [card(g) for g in shared]
            if single:
                out.append(individual_open(single) + "".join(card(g) for g in single) + "</details>")
        if v.not_sure:
            out.append('<section class="notsure"><h2>Not sure yet</h2><p>Do not reteach these yet. Ask the follow-up question first.</p>')
            rows = "".join(
                f"<tr><td>{student_link(n.student)}</td><td>{esc(n.root_name)} ({esc(n.root)})</td><td>{esc(n.why)}</td>"
                f"<td>{esc(n.followup.question_id + ': ' + n.followup.question_text) if n.followup else 'No question left in the pack: check by hand'}</td></tr>"
                for n in v.not_sure)
            out.append('<table><thead><tr><th>Student</th><th>Possible starting point</th><th>Why not sure</th>'
                       f"<th>Ask next</th></tr></thead><tbody>{rows}</tbody></table></section>")
        if v.no_gap:
            out.append(f'<details class="nogap"><summary>No gap found ({len(v.no_gap)})</summary><p>'
                       + ", ".join(student_link(c) for c in v.no_gap) + "</p></details>")
        if v.no_answers:
            out.append("<h2>Not enough answers</h2><p>" + ", ".join(student_link(c) for c in v.no_answers) + "</p>")
        if v.students:
            rows = "".join(
                f"<tr><td>{student_link(s.student)}</td><td>{s.score} of {s.answered}</td>"
                f"<td>{esc('; '.join(skill_label(names, r) for r in s.likely_roots)) or '-'}</td></tr>" for s in v.students)
            out.append('<h2>All students</h2><table><thead><tr><th>Student</th><th>Answers right</th>'
                       f"<th>Likely root skill</th></tr></thead><tbody>{rows}</tbody></table>")
        out.append("""<h2>Paste answers</h2><form method="post" action="/import"><p class="muted">CSV with the columns
<code>student_code,question_id,label</code>, one row per answer. Codes only, no names.</p>
<label for="csv">Answers CSV</label><br><textarea id="csv" name="csv" placeholder="student_code,question_id,label&#10;S001,F01Q1,A"></textarea>
<p><button type="submit">Load answers</button></p></form>""")
        return page("Class view", "".join(out), active="class")

    def map_page(self, name, show_all=False):
        cls, err = self._pick_class(name)
        if err:
            return err
        if not cls:
            return page("Skill map", "<h1>Class skill map</h1><p>No classes yet.</p>", active="map")
        p = build_plan(self.db, cls, self.session)
        counts = {g.skill_id: len(g.students) for g in p.groups}
        rows = rdb.run(self.db, "MATCH (s:Skill) OPTIONAL MATCH (s)-[:ANCHORED_IN]->(o:Outcome) "
                                "RETURN s.id AS id, s.name_en AS name, o.ref AS anchor ORDER BY id")
        every = {r["id"]: {"name": r["name"], "anchor": r["anchor"] or ""} for r in rows}
        requires = [(r["a"], r["b"]) for r in rdb.run(
            self.db, "MATCH (a:Skill)-[:REQUIRES]->(b:Skill) RETURN a.id AS a, b.id AS b ORDER BY a, b")]
        shown = every
        if not show_all and counts:
            chain = {r["id"] for r in rdb.run(
                self.db, "MATCH (s:Skill)-[:REQUIRES*0..]->(p:Skill) WHERE s.id IN $roots RETURN DISTINCT p.id AS id",
                {"roots": sorted(counts)})}
            shown = {k: v for k, v in every.items() if k in chain}
        toggle = (f'<a href="/map?class={esc(cls)}">Show only the roots and the skills they need</a>' if show_all or not counts
                  else f'<a href="/map?class={esc(cls)}&amp;all=1">Show all {len(every)} skills</a>')
        top = max(counts.values(), default=0)
        body = (f"<h1>Class skill map - Class {esc(cls)}</h1>"
                + self._picker("/map", cls, '<input type="hidden" name="all" value="1">' if show_all else "")
                + f'<p class="lead">Earlier skills on the left, later skills on the right; a line means "needs". A darker box '
                f"means more students in class {esc(cls)} whose likely root is that skill; click a dark box to open its "
                f"reteach group. Showing {len(shown)} of {len(every)} skills. <span class=\"noprint\">{toggle}</span></p>"
                + legend_html()
                + f'<p class="heat">Students with this likely root: <i style="background:#fff"></i> 0 '
                f'<i style="background:hsl(215,25%,61%)"></i> some <i style="background:hsl(215,25%,32%)"></i> {top} (most)</p>'
                + f'<div class="mapbox">{map_svg(shown, requires, counts, cls, set(counts))}</div>')
        return page(f"Skill map {cls}", body, active="map")

    def student(self, code):
        if not STUDENT_CODE.match(code):
            return error_page("A student code has 1-12 letters, digits, '-' or '_': codes, not names.")
        dg = Diagnoser(self.db, self.session)
        d = dg.diagnose(code)
        out = [f"<h1>Student {esc(code)}</h1>"]
        if d.outcome == "no_answers":
            out.append("<div class=\"card\">Not enough answers for this student yet. "
                       '<a href="/enter">Enter answers</a>.</div>')
            return page(f"Student {code}", "".join(out), active="class")
        out.append(f'<p class="lead">{d.score} of {d.answered} answers right.</p>')
        if d.very_low:
            out.append(f'<div class="card lowscore" role="note"><strong>{esc(LOW_NOTE)}.</strong> Under 40% right: '
                       "guessing or a bad day explains this as well as a skill gap.</div>")
        if d.outcome == "no_gap":
            out.append('<div class="card">No gap found. Every skill with answers looks fine.</div>')
        for f in d.findings:
            likely = f.result == LIKELY
            anchor = f.anchors.get(f.root, "")
            anchor_html = f' <span class="cp">{esc(anchor)}</span>' if anchor else ""
            title = (f'<span class="tag">Likely gap</span> {esc(f.root_name)} ({esc(f.root)}){anchor_html}' if likely else
                     f'<span class="tag sure">Not sure yet</span> Possible starting point: {esc(f.root_name)} ({esc(f.root)}){anchor_html}')
            body = [f"<h2>{title}</h2>"]
            if f.prereqs:
                items = "".join(f"<li>{esc(p['name'])} ({esc(p['id'])}): {esc(STATUS_WORDS[p['status']])}</li>" for p in f.prereqs)
                body.append(f"<p>Earlier skills this one needs:</p><ul>{items}</ul>")
            else:
                body.append("<p class=\"muted\">This skill has no earlier skill in the map.</p>")
            if not likely:
                if f.root_status != "gap":
                    body.append("<p>Too few wrong answers on this skill to call it a gap.</p>")
                if f.followup:
                    body.append(f"<p><strong>Ask next:</strong> {esc(f.followup.question_id)} (skill {esc(f.followup.skill_id)}): "
                                f"{esc(f.followup.question_text)} <span class=\"muted\">- {esc(f.followup.reason)}</span></p>")
                else:
                    body.append("<p><strong>No question left in the pack for this. Please check by hand.</strong></p>")
            rows = [
                f"<tr><td>{esc(g['e'].question_id)}: {esc(g['e'].question_text)}</td>"
                f"<td>{esc(g['e'].chosen_label)}: {esc(g['e'].chosen_text)}</td>"
                f"<td>{esc(g['e'].misconception or 'no known misconception')}{source_html(g['e'])}</td>"
                f"<td>{' | '.join(esc(p) for p in g['paths'])}{curriculum_html(g['curriculum'])}</td></tr>"
                for g in group_evidence(f.evidence, f.anchors)]
            head = ('<table><thead><tr><th>Question</th><th>Chose</th><th>Misconception</th>'
                    '<th>Skill path to the root</th></tr></thead><tbody>')
            body.append("<h3>Evidence</h3><p class=\"muted\">Wrong answer, the misconception it suggests, and the skill path down to the root.</p>"
                        f"{head}{''.join(rows[:EVIDENCE_SHOWN])}</tbody></table>")
            if len(rows) > EVIDENCE_SHOWN:
                body.append(f'<details class="more"><summary>Show all {len(rows)} rows</summary>'
                            f"{head}{''.join(rows[EVIDENCE_SHOWN:])}</tbody></table></details>")
            out.append(f'<div class="card {"likely" if likely else "unsure"}">{"".join(body)}</div>')
        skill_rows = "".join(
            f"<tr><td>{esc(sid)} {esc(dg.names[sid])}</td><td>{t.right}</td><td>{t.wrong}</td><td>{esc(STATUS_WORDS[t.status])}</td></tr>"
            for sid, t in sorted(d.statuses.items()))
        out.append('<details><summary>All skills for this student</summary><table><thead><tr><th>Skill</th><th>Right</th>'
                   f"<th>Wrong</th><th>Status</th></tr></thead><tbody>{skill_rows}</tbody></table></details>")
        return page(f"Student {code}", "".join(out), active="class")

    def enter_form(self, picked=()):
        rows = rdb.run(self.db, "MATCH (s:Skill)<-[:TESTS]-(q:Question)-[:HAS_OPTION]->(o:Option) "
                                "RETURN s.id AS sid, q.id AS qid, q.text AS qtext, o.label AS label, o.text AS otext "
                                "ORDER BY qid, label")
        questions = {}
        for r in rows:
            questions.setdefault(r["qid"], {"text": r["qtext"], "pack": pack_of(r["sid"]), "options": []})[
                "options"].append((r["label"], r["otext"]))
        order = [p["name"] for p in PACKS.values()] + ["other"]
        packs = sorted({q["pack"] for q in questions.values()}, key=order.index)
        if "all" in picked:
            chosen = set(packs)
        else:
            chosen = {p for p in picked if p in packs} or set(packs[:1])     # default: one pack, so the form stays short
        boxes = "".join(f'<label><input type="checkbox" name="pack" value="{esc(p)}"{" checked" if p in chosen else ""}> '
                        f'{esc(p)}</label> ' for p in packs)
        out = ['<h1>Enter answers</h1><p class="lead">One student at a time. Use a code such as 11A02: codes, not names. '
               "You can leave a question blank.</p>"]
        if len(packs) > 1:
            out.append('<form method="get" action="/enter" class="picker"><span>Show questions from:</span> ' + boxes +
                       '<button type="submit">Show</button> <a href="/enter?pack=all">Select all packs</a></form>')
        out.append('<form method="post" action="/enter"><label for="student">Student code</label><br>'
                   '<input type="text" id="student" name="student" maxlength="12" required pattern="[A-Za-z0-9_\\-]{1,12}" '
                   'autocomplete="off" placeholder="11A02"><br>'
                   '<label for="class_name">Class name (optional)</label><br>'
                   '<input type="text" id="class_name" name="class_name" maxlength="12" pattern="[A-Za-z0-9_\\-]{1,12}" '
                   'autocomplete="off" placeholder="11A">')
        shown = [(qid, q) for qid, q in questions.items() if q["pack"] in chosen]
        out.append(f'<p class="lead">{len(shown)} questions shown, from: {esc(", ".join(p for p in packs if p in chosen))}.</p>')
        for qid, q in shown:
            opts = "".join(f'<label><input type="radio" name="q_{esc(qid)}" value="{esc(l)}"> {esc(l)}. {esc(t)}</label>'
                           for l, t in q["options"])
            out.append(f"<fieldset><legend>{esc(qid)}: {esc(q['text'])}</legend>{opts}</fieldset>")
        out.append('<p><button type="submit">Save answers and see the result</button></p></form>')
        return page("Enter answers", "".join(out), active="enter")

    def _plan(self, name):
        if not CLASS_NAME.match(name):
            return None, error_page("A class name has 1-12 letters, digits, '-' or '_', for example 6A.", 400, "plan")
        try:
            return build_plan(self.db, name, self.session), None
        except ValueError as e:
            return None, error_page(str(e), 404, "plan")

    def plan_page(self, name):
        if not name:
            items = "".join(f'<li><a href="/plan?class={esc(c)}">Class {esc(c)}</a></li>' for c in class_names(self.db))
            body = ("<h1>Reteach plan</h1><p class=\"lead\">Pick a class. Load answers with a <code>class_name</code> "
                    "column to see a class here.</p>" + (f"<ul>{items}</ul>" if items else "<p>No classes yet.</p>"))
            return page("Reteach plan", body, active="plan")
        p, err = self._plan(name)
        if err:
            return err
        tools = (f'<p class="noprint"><a href="/plan.csv?class={esc(name)}">Download CSV (codes only)</a> - '
                 "use your browser's Print to print or save as PDF.</p>")
        body = plan_body_html(p, links=True, how=self.how_html()).replace("</h1>", "</h1>" + self._picker("/plan", name) + tools, 1)
        return page(f"Reteach plan {name}", body, active="plan")

    def plan_download(self, name):
        p, err = self._plan(name)
        if err:
            return err
        return Response(200, plan_csv(p).encode("utf-8"),
                        {"Content-Type": "text/csv; charset=utf-8",
                         "Content-Disposition": f'attachment; filename="reteach-plan-{name}.csv"'})

    def retest_page(self, after, before="", cls=""):
        before = before or self.session
        form = ('<h2>Enter retest answers</h2><form method="post" action="/import"><p class="muted">After reteaching, '
                "paste the new answers here under a new session name (for example <code>retest</code>). "
                "Codes only, no names.</p><label for=\"session\">Session name</label><br>"
                '<input type="text" id="session" name="session" value="retest" maxlength="12" required '
                'pattern="[A-Za-z0-9_\\-]{1,12}"><br><label for="csv">Answers CSV</label><br>'
                '<textarea id="csv" name="csv" placeholder="student_code,question_id,label"></textarea>'
                '<p><button type="submit">Load retest answers</button></p></form>')
        if not after:
            items = "".join(f'<li><a href="/retest?after={esc(s)}">Compare {esc(s)} with {esc(before)}</a></li>'
                            for s in sessions(self.db) if s != before)
            body = ('<h1>Retest</h1><p class="lead">After reteaching, see which roots are cleared, which remain and '
                    "which are new.</p>" + (f"<ul>{items}</ul>" if items else "<p>No retest answers yet.</p>") + form)
            return page("Retest", body, active="retest")
        for v in (after, before, cls):
            if v and not CLASS_NAME.match(v):
                return error_page("Session and class names have 1-12 letters, digits, '-' or '_'.", 400, "retest")
        try:
            changes = compare(self.db, before, after, cls or None)
        except ValueError as e:
            return error_page(str(e), 404, "retest")
        names = _names(self.db)

        def skills(items, with_status=False):
            if with_status:
                return "; ".join(f"{esc(names.get(s, s))} ({esc(s)}) - {esc(WORDS[st])}" for s, st in items)
            return "; ".join(f"{esc(names.get(s, s))} ({esc(s)})" for s in items)

        rows = "".join(
            f"<tr><td>{student_link(c.student)}</td><td>{skills(c.cleared) or '-'}</td>"
            f"<td>{skills(c.remaining, True) or '-'}</td><td>{skills(c.new, True) or '-'}</td>"
            f"<td>{skills(c.not_retested) or '-'}</td></tr>"
            for c in changes if c.before or c.new)
        title = f"Retest: {after} compared with {before}" + (f", Class {cls}" if cls else "")
        demo = ""
        if self.store_name.endswith("data/classes.rl") and after == "retest":     # the shipped demo store
            demo = ('<div class="card unsure" role="note"><strong>Demo data: made-up retest answers</strong> '
                    "(examples/classes/retest_6A.csv and retest_11A.csv), not real students.</div>")
        body = (f"<h1>{esc(title)}</h1>{demo}<p class=\"lead\">Each session is judged on its own answers. A skill with no "
                "retest answer is listed as not retested, never as cleared.</p>"
                "<table><thead><tr><th>Student</th><th>Cleared</th><th>Remaining</th><th>New</th><th>Not retested</th>"
                f"</tr></thead><tbody>{rows}</tbody></table>")
        return page("Retest", body, active="retest")

    QUIZ_HEAD = "question_id,text,option_a,option_b,option_c,option_d,correct"

    def quiz_form(self):
        body = ('<h1>My own quiz</h1><p class="lead">Paste your own multiple-choice quiz. We suggest a skill for each '
                "question; you check and confirm them before anything is saved.</p>"
                '<form method="post" action="/quiz"><label for="csv">Quiz CSV</label><br>'
                f'<textarea id="csv" name="csv" placeholder="{esc(self.QUIZ_HEAD)}&#10;G01,1/3 + 1/4 = ?,2/7,7/12,2/12,1/12,B">'
                "</textarea><p class=\"muted\">Columns: <code>" + esc(self.QUIZ_HEAD) + "</code>. 2 to 4 options; "
                "correct is the letter of the right option.</p><p><button type=\"submit\">Suggest skills</button></p></form>")
        return page("My own quiz", body, active="quiz")

    def post_quiz(self, form):
        text = (form.get("csv") or [""])[0]
        rows = parse_quiz(text)
        every = list_skills(self.db)
        out = ['<h1>Check the skill for each question</h1><p class="lead">The first suggestion is selected. '
               "It is only a guide: change any that are wrong. Nothing is saved until you confirm.</p>"
               '<form method="post" action="/quiz/add">'
               f'<input type="hidden" name="csv" value="{esc(text)}">'
               '<label for="name">Quiz name</label><br><input type="text" id="name" name="name" value="my_quiz" '
               'maxlength="20" required pattern="[A-Za-z0-9_\\-]{1,20}">']
        for r, res in suggest(self.db, rows):
            first = res.suggestions[0].skill_id if res.suggestions else ""
            sugg = {s.skill_id for s in res.suggestions}
            opts = ['<option value="">- pick a skill -</option>'] if not first else []
            ordered = [s for s in every if s["id"] in sugg] + [s for s in every if s["id"] not in sugg]
            for s in ordered:
                mark = " (suggested)" if s["id"] in sugg else ""
                sel = " selected" if s["id"] == first else ""
                opts.append(f'<option value="{esc(s["id"])}"{sel}>{esc(s["id"])} {esc(s["name"])}{mark}</option>')
            out.append(f'<fieldset><legend>{esc(r["id"])}: {esc(r["text"])}</legend>'
                       f'<label for="skill_{esc(r["id"])}">Skill</label> '
                       f'<select id="skill_{esc(r["id"])}" name="skill_{esc(r["id"])}" required>{"".join(opts)}</select>'
                       + ("" if first else ' <span class="muted">No suggestion: please pick one.</span>') + "</fieldset>")
        out.append('<p><button type="submit">Confirm and add this quiz</button></p></form>')
        return page("Check skills", "".join(out), active="quiz")

    def post_quiz_add(self, form):
        rows = parse_quiz((form.get("csv") or [""])[0])
        for r in rows:
            r["skill_id"] = (form.get(f"skill_{r['id']}") or [""])[0].strip().upper()
        cov = add_quiz(self.db, rows, (form.get("name") or [""])[0].strip())
        names = {s["id"]: s["name"] for s in list_skills(self.db)}
        body = (f"<h1>Quiz {esc(cov.name)} added</h1><pre style=\"white-space:pre-wrap\">{esc(format_coverage(cov, names))}</pre>"
                '<p><a href="/enter">Enter answers</a> for these questions, then see the <a href="/">class view</a>.</p>')
        return page("Quiz added", body, active="quiz")

    def search_page(self, text):
        out = ['<h1>Find a skill for my question</h1><p class="lead">Type a question from your own worksheet. '
               "We suggest up to three skills; you decide which one fits.</p>"
               f'<form method="get" action="/search"><label for="q">Your question</label><br>'
               f'<input type="search" id="q" name="q" value="{esc(text)}" maxlength="200" placeholder="1/2 + 1/3"> '
               '<button type="submit">Suggest skills</button></form>']
        if text.strip():
            r = search(self.db, text)
            if r.suggestions:
                items = "".join(f'<li><strong>{esc(s.skill_id)}</strong> {esc(s.name)} - '
                                f'<a href="/skill/{esc(s.skill_id)}">This is the skill</a></li>' for s in r.suggestions)
                out.append(f'<h2>Suggested skills</h2><p class="muted">Words used: {esc(" ".join(r.words))}</p><ul>{items}</ul>')
            else:
                items = "".join(f'<li><a href="/skill/{esc(s["id"])}">{esc(s["id"])} {esc(s["name"])}</a></li>' for s in r.all_skills)
                out.append(f'<h2>No suggestion</h2><p>We could not match this question. Pick from the full skill list:</p><ul>{items}</ul>')
        return page("Find a skill", "".join(out), active="search")

    def skill(self, skill_id):
        ctx = skill_context(self.db, skill_id)
        if ctx is None:
            return error_page("No such skill.", 404)
        earlier = "".join(f"<li>{esc(p['id'])} {esc(p['name'])}</li>" for p in ctx.earlier) or "<li>None: this is a starting skill.</li>"
        qs = "".join(f"<li><strong>{esc(q['id'])}</strong>: {esc(q['text'])}</li>" for q in ctx.questions)
        body = (f"<h1>{esc(ctx.name)} ({esc(ctx.skill_id)})</h1>"
                f"<h2>Earlier skills to check</h2><p class=\"muted\">If students get questions on this skill wrong, "
                f"these come first (closest first).</p><ul>{earlier}</ul>"
                f"<h2>Quiz questions in the pack for this skill</h2><ul>{qs}</ul>")
        return page(ctx.name, body, active="search")

    # ------------------------------------------------------------------ forms
    def post_enter(self, form):
        code = (form.get("student") or [""])[0].strip()
        cls = (form.get("class_name") or [""])[0].strip()
        rows = [{"student_code": code, "question_id": k[2:], "label": v[0], "class_name": cls}
                for k, v in form.items() if k.startswith("q_") and v and v[0]]
        if not rows:
            return error_page("Pick at least one answer before saving.")
        load_answers(self.db, rows, session=self.session)
        return redirect(f"/student/{code}")

    def post_import(self, form):
        text = (form.get("csv") or [""])[0]
        reader = csv.DictReader(io.StringIO(text))
        if not {"student_code", "question_id", "label"} <= set(reader.fieldnames or []):
            return error_page("The first line must be: student_code,question_id,label")
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]
        if not rows:
            return error_page("No answer rows found.")
        session = (form.get("session") or [""])[0].strip() or self.session
        if not CLASS_NAME.match(session):
            return error_page("A session name has 1-12 letters, digits, '-' or '_', for example retest.")
        load_answers(self.db, rows, session=session)
        return redirect("/" if session == self.session else f"/retest?after={session}")


def make_server(db, host="127.0.0.1", port=8000, session="default", store_name=":memory:"):
    """Build the (single-threaded) server. Call serve_forever() on the thread that owns `db`."""
    app = App(db, session, store_name)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, r):
            self.send_response(r.status)
            for k, v in {**r.headers, "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff",
                         "Cache-Control": "no-store", "Content-Length": str(len(r.body))}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(r.body)

        def do_GET(self):
            u = urlparse(self.path)
            self._send(app.handle("GET", u.path, parse_qs(u.query), {}, dict(self.headers)))

        def do_POST(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                self._send(error_page("That is too much data for one form.", 413))
                return
            form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"), keep_blank_values=True)
            self._send(app.handle("POST", urlparse(self.path).path, {}, form, dict(self.headers)))

        def log_message(self, fmt, *args):
            pass

    server = HTTPServer((host, port), Handler)
    server.app = app
    return server
