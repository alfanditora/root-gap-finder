# Root Gap Finder

**A maths teacher's question: "This student keeps getting it wrong. Which earlier skill should I reteach first?"**

Code: https://github.com/alfanditora/root-gap-finder

Built for the Relate by Neo4j hackathon, for a maths teacher in any country with a class quiz. The teacher gives a
multiple-choice quiz, enters the answers, and gets a **likely root gap** (or "not sure yet"), the **evidence path**, a
**follow-up question**, and **class groups** that end with an action such as *"Reteach Common multiples (LCM) (F05) to
these 2 students: S003, S008"*. Six skill packs go from fractions to trigonometry and complex numbers, and a gap can be
traced across them: a wrong answer in trigonometry can lead back to algebra and then to a fraction skill. Every skill
is anchored to the **Common Core State Standards for Mathematics** (CCSS); other frameworks plug in the same way.

> **Same score, different gap.** In the demo class, S001 and S003 both get 33 of 36 right. A score cannot tell them
> apart. S001 is missing *adding fractions with different denominators* (F10); S003 is missing *common multiples* (F05).

## Quick start
```
pip install -r requirements.txt && pip install -e .
rootgap serve --db data/classes.rl      # then open http://127.0.0.1:8000 (class 11A first)
rootgap groups --db data/fractions.rl   # the same idea as text, on the small demo
```
S-codes (S001-S010) belong to the small demo (`examples/class_demo.csv`, in `data/fractions.rl`).
11A, 5A, 5B and 6A are the full demo classes in `data/classes.rl`. All students are made up. Full setup: "Setup" below.

## Results at a glance
Can it find a planted root gap in made-up students? Held-out seeds 4-5 only (not used to choose any rule), full quiz.
"Found" means the only likely root named was the planted one. The default rule is what the tool uses; `--rank top` is
an option. The simple count reteaches the skill with the most wrong answers. Copied by `scripts/results_glance.py` from
`docs/results/ranking_study_*.txt`; details in "Baseline test" below. Made-up data that favours ranking: **not proof
for a real classroom**.

<!-- glance:start -->
| Held-out seeds 4-5, made-up students | Found | Wrong root | Not sure | Simple count (most wrong answers): found / wrong |
|---|---|---|---|---|
| Fractions, default rule | 70.8% | 24.2% | 5.0% | 75.0% / 25.0% |
| Fractions, --rank top | 83.8% | 11.2% | 5.0% | 75.0% / 25.0% |
| Six packs, default rule | 24.8% | 66.6% | 8.6% | 45.8% / 54.2% |
| Six packs, --rank top | 58.9% | 32.5% | 8.6% | 45.8% / 54.2% |
<!-- glance:end -->

## Visual explanation

Run `rootgap serve --db data/classes.rl` and open http://127.0.0.1:8000. The home page shows one class at a time
(11A by default) with a summary strip. Every picture below is drawn by the server as plain SVG from the same query
results the text comes from: no scripts, no outside files, so it works offline and prints.

**Evidence path diagram on every reteach group.** Left to right: the wrong answer, the misconception it suggests, the
skill it was on, then down through earlier skills to the root (thick border). Up to three paths are drawn, the ones
seen in the most students; the rest stay as a text list under "+N more paths". Boxes are coloured by pack with an
Okabe-Ito palette and also carry the skill code and the pack name, so colour is never the only signal. Here class 11A's
group for F03 shows the cross-pack path T04 > A05 > F03 (trig, then algebra, then fractions):

![Reteach group F03 for class 11A with its evidence path diagram](assets/screens/plan-11A-group-F03.png)

**Class skill map** (`/map?class=11A`). Skills as a left-to-right layered map: a skill's column is the length of its
longest prerequisite chain, and a line means "needs". The darker the box, the more students in the class whose likely
root is that skill (the number is in the circle). It shows the class's roots and the skills they need, with a link to
all 45 skills. Clicking a dark box opens its reteach group.

![Class skill map for class 11A](assets/screens/map-11A-1440.png)

**How Relate found this.** Each group has a fold-out box with the real Cypher queries from `rootgap/diagnose.py` (the
page prints the same constants the code runs, and a test checks this), the store file, its live node and relationship
counts, and the Relate features each query uses.

![The How Relate found this box](assets/screens/how-relate-found-this.png)

## Read this first (limits)
- **The fraction skill pack is an unreviewed draft** written by Claude, and so are the decimal and percent packs. Their
  curriculum anchors (CCSS Math codes) are our own mapping, and no teacher has checked them. Do not use them in a
  classroom before a teacher has reviewed them.
- **The algebra, trigonometry and complex-number packs are author-written, not teacher-reviewed** (written by Claude in
  this project). Their misconceptions come from common teaching knowledge, not from checked research.
- **All students in this repository are made up** (`examples/class_demo.csv`, codes S001-S010, and the four classes in
  `examples/classes/`, codes like 6A17 or 11A05). Use student **codes, never names**, and never commit real student data.
- We say **"likely gap"**. The tool never grades or labels a student.
- No chatbot, no AI agent, **no API keys, no LLM calls at runtime**. Everything is rules over a graph.
- Not new: Math Academy and Eedi already do forms of diagnosis. The closest hackathon entry we saw, Pathway, plans a route
  to a chosen course; this tool works back from wrong answers to the broken earlier skill.
- **Some option-to-misconception links fit only loosely** (for example the C05 options that drop the i, and A08Q2
  option C). `docs/review/option_misconception_table.csv` lists every link so anyone can check them; no teacher has
  reviewed them.
- No teacher has been consulted yet (see Roadmap).

## Use cases
A teacher in any country gives a class quiz, from our packs or their own. All data below is made up. The shipped store
`data/classes.rl` holds all six packs, three fraction classes (5A, 5B, 6A, 84 students) with a retest of 6A, and a
Grade 11 class (11A, 28 students) that answered all 131 questions, with a made-up demo retest of 11A.

**1. "Who do I reteach what, tomorrow?"** One page per class, ready to print:

```
rootgap plan --class 6A --db data/classes.rl --html plan-6A.html --csv plan-6A.csv
```
Groups are formed by shared likely root and **named by the skill** (for example *Group 2: Common multiples (LCM) (F05) -
CCSS Math 6.NS.4*), never by ability. Each group shows the student codes, the evidence path (`F05; F10 > F05`), the
misconceptions seen, and three starting questions from the pack. Students the tool is not sure about get a separate list
with one follow-up question each, and there is a "no gap found" list. The page ends with a reminder that groups come from
one quiz and should be re-formed as skills improve. The CSV has student codes only. In the browser: `rootgap serve`, then
"Reteach plan".

**2. "Did the reteaching work?"** Enter the new answers in a second session and compare:

```
rootgap answers examples/classes/retest_6A.csv --session retest --db my.rl
rootgap retest --after retest --class 6A --db data/classes.rl
```
For each student: roots **cleared**, **remaining**, **new**, and **not retested**. Each session is judged on its own
answers; a skill with no retest answer is never called cleared. On the made-up 6A retest: 20 cleared, 2 remaining,
2 new, 8 not retested. The made-up 11A demo retest (`examples/classes/retest_11A.csv`, also on the Retest compare page)
gives 19 cleared, 2 remaining, 1 new, 19 not retested.

**3. "I want to use my own quiz."** A teacher's quiz CSV (`question_id,text,option_a..option_d,correct`):

```
rootgap quiz suggest examples/my_quiz.csv --db data/fractions.rl --out my_quiz_checked.csv
rootgap quiz add my_quiz_checked.csv --name ulangan1 --db my.rl
```
`suggest` uses the full-text search to propose a skill for each question and fills in `skill_id` for the teacher to
check. `add` refuses any question without a confirmed skill, then reports the skills the quiz does not test. Teacher
questions have no option-to-misconception links, so the tool warns that the evidence is weaker and there will be more
"not sure yet" (a test shows it: three wrong answers on one skill give "not sure yet", not "likely").

**4. "Same score, different gap", now in a whole class.** The demo classes plant four such pairs. In 6A, two students
both get 30 of 36 and both miss *adding fractions with different denominators*, but one's likely root is *common
multiples* (F05) and the other's is *adding fractions with the same denominator* (F09).

**5. Topics that build on each other.** Packs name the packs they need (`depends_on.txt`), and prerequisites and
misconceptions can point into earlier packs, so a root can be found in an earlier pack. In the Grade 11 class:

```
rootgap plan --class 11A --db data/classes.rl
```
One made-up student misses solving right triangles (T04), two-step equations (A05) and multiplication facts (F03). The
plan puts them in the group *Multiplication and division facts (F03) - CCSS Math 3.OA.7*, with the evidence path
`T04 > A05 > F03`: trigonometry back to algebra back to a fraction-pack skill. 11A also has three "same score, different
gap" pairs; for example two students both miss solving right triangles, one because of the trig ratios (T03), the other
because of two-step equations (A05).

**What the demo classes also showed (not tuned away):** every made-up **guesser** (6 of 6) and 6 of 9 slip-prone students
still got a "likely gap". The rules **cannot tell** random guessing from a real gap; a teacher should treat a likely gap
from a very low or very noisy score with care: below 40% right, the student page, plan page and class view now say
"Very low overall score: check by hand before reteaching". We tried one fix: report "answers look random, retest" when no misconception
appears twice in the wrong answers behind a likely root. On the demo classes it still named a likely gap for 4 of 6
guessers, and on the baseline (full quiz, seeds 1-5) the planted root found fell from 71.6% to 25.4%, so we removed it. Groups of planted gaps, missing answers ("not sure yet", never a guess)
and "no gap found" came out as planted, but the planted profiles were written to fit our own rules, so this is a check
of the code, not evidence that it works in a classroom.

## How Relate is used
**Relate mode: single file.** The demo store is `data/classes.rl`. A teacher's class data persists in that one file
between sessions, and it is easy to copy, back up and inspect.
Everything lives in Relate stores, each a **single `.rl` file**: `data/fractions.rl` (fraction pack and the 10-student demo),
`data/classes.rl` (all six packs, classes 5A, 5B, 6A and 11A, with retests of 6A and 11A) and `data/eedi.rl` (the Eedi reference layer, kept apart).
We chose single files because they are easy to ship in a repo and easy for a judge to open and inspect, with no server to run.

```
(:Question)-[:TESTS]->(:Skill)
(:Question)-[:HAS_OPTION]->(:Option {correct})
(:Option)-[:REVEALS]->(:Misconception)-[:HINDERS]->(:Skill)
(:Skill)-[:REQUIRES]->(:Skill)              // a REQUIRES b: b comes first
(:Student {code})-[:CHOSE {session}]->(:Option)
(:Student)-[:IN_CLASS]->(:Class {name})
(:Skill)-[:ANCHORED_IN]->(:Outcome {framework, code, text, status}) // e.g. CCSS Math 5.NF.1
(:Misconception)-[:REPORTED_IN]->(:Source {ref, status, url})     // research reference, verified or unverified
(:Quiz {name})-[:INCLUDES]->(:Question {source:'teacher'})        // a teacher's own quiz
// separate store data/eedi.rl:
(:EediMisconception {id, name})-[:SEEN_IN {pct}]->(:EediConstruct)
```

Relate features we rely on (checked by `python scripts/verify_relate.py` and by the tests):
- **Variable-length paths and `EXISTS { ... }` subqueries** to find root skills: candidate skills with no other candidate
  below them along `REQUIRES*` (`rootgap/diagnose.py`). The reteach plan shows this query, the answers query (multi-hop
  match with `OPTIONAL MATCH` and parameters) and the path query under "How Relate found this", with live `count()`
  totals of the store's nodes and relationships. The skill map uses `REQUIRES*0..` to keep the class's roots and the
  skills they need.
- **`shortestPath`** to build the evidence path from a wrong answer's skill down to the root; the plan page draws each
  path as an SVG diagram.
- **Loop check** with `EXISTS { MATCH (s)-[:REQUIRES*1..]->(s) }` in the pack checker.
- **Full-text indexes** (`db.index.fulltext.queryNodes`) for question search, on skills and on question text.
- **Uniqueness constraints** on every id (`Student.code` for students) and `UNWIND $rows ... MERGE` loading, so loading
  twice never duplicates.
- **Transactions** around each load, **read-only connections** for every command that only reads, and `.rl` single-file storage.
- A single-threaded web server, because a Relate connection stays on one thread and there is one writer per store.
- **Sessions on a relationship property** (`CHOSE {session}`) so a retest sits beside the first quiz in the same graph.
- **Cross-pack `REQUIRES` and `REVEALS`**: algebra, trigonometry and complex numbers point into earlier packs (for example
  T04 -> A05 -> F03), and a wrong option can reveal a misconception from an earlier pack; the root query and
  `shortestPath` walk across packs in one graph.
- **Graph queries for coverage**: `NOT EXISTS { MATCH (:Quiz)-[:INCLUDES]->(:Question)-[:TESTS]->(s) }` lists the skills a
  teacher's quiz does not test; `ANCHORED_IN` and `REPORTED_IN` put the curriculum and the research behind each step of
  the evidence path.
- A **second full-text index** over the Eedi reference store (`EediMisconception`) to suggest similar misconceptions.

## Setup
Python 3.10 or newer. Tested on Python 3.13, Windows.

```
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt   # relate-db==1.5.0 and pytest
pip install -e .                  # adds the `rootgap` command
python scripts/verify_relate.py   # should end with ALL OK
python -m pytest                  # all tests pass
```

Try it on the shipped demo store (no setup beyond the above):

```
rootgap groups --db data/fractions.rl
```
Without `pip install -e .` you can run `python -m rootgap ...` instead.

## Commands
```
rootgap load packs/fractions --db data/fractions.rl     # load a skill pack (safe to run twice)
rootgap check --db data/fractions.rl                    # loops, skills with no question, one correct option, ...
rootgap check --pack packs/fractions                    # also catches dangling ids in the files
rootgap answers examples/class_demo.csv --db data/fractions.rl
rootgap diagnose S001 --db data/fractions.rl            # likely root, evidence path
rootgap next S005 --db data/fractions.rl                # the follow-up question to ask
rootgap groups --db data/fractions.rl                   # class groups with a teacher action
rootgap search "1/2 + 1/3" --db data/fractions.rl       # suggest up to 3 skills; add --pick 1 to confirm one
rootgap baseline --db data/fractions.rl --seed 1        # compare with "most wrong answers"
rootgap baseline --db data/fractions.rl --seed 1 --seeds 5 --followups 3   # does asking follow-up questions help?
rootgap plan --class 6A --db data/classes.rl           # reteach plan for one class; add --html / --csv to export
rootgap retest --after retest --class 6A --db data/classes.rl   # cleared, remaining, new
rootgap quiz suggest examples/my_quiz.csv --db data/fractions.rl # suggest a skill per question of your own quiz
rootgap quiz add my_quiz_checked.csv --name ulangan1 --db my.rl  # load it after you checked every skill
rootgap eedi load reference/eedi/eedi_fractions_decimals.csv --db data/eedi.rl   # reference layer, own store
rootgap eedi suggest --pack packs/fractions --db data/eedi.rl    # candidate links, for the pack author to confirm
rootgap eedi links packs/fractions/eedi_links.csv               # only the links marked confirmed = yes
rootgap serve --db data/classes.rl                      # local page at http://127.0.0.1:8000
```
`serve` listens on 127.0.0.1 only and opens the store for writing, so stop it before opening the same file elsewhere.
To use your own class, build a store with `rootgap load` and `rootgap answers`; do not edit the shipped demo store.
`python scripts/build_demo_store.py` rebuilds the three shipped stores. `python scripts/make_demo_classes.py` rewrites the
made-up classes (fixed seed). `python scripts/fetch_eedi.py` downloads and filters the Eedi data again.

## How the diagnosis works (short and explainable)
1. Per student and skill, count right and wrong answers on questions that test the skill. A wrong option whose
   misconception hinders a *different* skill also adds one wrong to that skill.
2. Status: **gap** (wrong >= 2 and wrong > right), **ok**, **unsure**, or **untested**.
3. Candidates = gap skills and unsure skills. **Roots** = candidates with no other candidate below them. There can be several.
4. The result is **likely** if the root is a gap and all its direct prerequisites are ok. Otherwise **not sure yet**.
5. For "not sure yet", we ask one follow-up: an unanswered question on an untested prerequisite, else on the root; if none
   is left, we say to check by hand. "Not sure yet" students are never put in a reteach group.
6. No candidates: "no gap found". No answers: "not enough answers". We never invent a root.

## Question search
A teacher types a question from their own worksheet; the tool suggests up to three skills and the teacher confirms one
(then sees the earlier skills to check and the pack's quiz questions). Text such as `1/2 + 1/3` would be a syntax error in
Relate's full-text query, so the question is first turned into plain letters-only words (`+` becomes "add subtract", two
fractions with different denominators become "different denominator", `x` or the times sign becomes "multiply", plus a few
Indonesian words such as jumlah, kurang, kali, sederhanakan). Nothing else reaches the index.
The rules were written while looking at a few example questions, so **we do not claim any accuracy figure**. Test it with
your own questions.

## Baseline test: what does the graph add?
`rootgap baseline` makes up students, each with **one planted root gap**: questions on that skill and on every skill that
needs it are mostly wrong (85%), all others mostly right (10% slips and guesses). It compares:
- **Root Gap Finder**: found = the only likely root named was the planted one.
- **Obvious method**: reteach the skill with the most wrong answers (questions that test it only; ties by id).

Real results, 240 made-up students per run (20 per planted root), seeds 1 to 5, settings fixed before the first run.
**Fraction pack only** (the original test, unchanged; saved run: `docs/results/baseline_fractions.txt`):

| Average over 5 seeds | Root Gap Finder | Most wrong answers |
|---|---|---|
| Planted root found | 71.6% | 74.8% |
| Wrong root named | 22.8% | 25.2% |
| Not sure yet / no root named | 5.6% | 0% |
| Planted root among the likely roots (extra roots allowed) | 84.9% | n/a |

**The graph does not win on this test.** The simple method finds the planted root slightly more often overall, and our
method names slightly fewer wrong roots and says "not sure yet" when the evidence is thin. The pattern per skill is
clearer: the graph does better on deep, early skills (for example seed 1: F01 19 vs 15, F03 17 vs 12, F05 17 vs 14), where
many later skills are also wrong and "most wrong answers" points at a later skill. It does worse on later skills such as
F08 and F10, where one random slip elsewhere can create an extra root. Remember: the data is **made up**, it **assumes our
own skill map**, and it **does not prove results in a real classroom**.

**All six packs** (45 skills, 131 questions, 900 made-up students per seed, seeds 1 to 5, same rules, nothing tuned;
saved runs: `docs/results/baseline_all_packs.txt`, per skill for seed 1: `docs/results/baseline_all_packs_seed1.txt`):

<!-- allpacks:start -->
| Method | Found | Wrong | Not sure |
|---|---|---|---|
| Root Gap Finder | 25.4% | 66.0% | 8.6% |
| Most wrong answers | 45.7% | 54.3% | - |
<!-- allpacks:end -->

**On all six packs our method does much worse.** The planted root is among our likely roots for 66.4% of the seed-1
students, but "found" needs it to be the *only* likely root. With 131 questions over 45 skills, random slips on
unrelated skills (and wrong options that point to misconceptions in other skills) create extra roots, so we name a
wrong root far more often. "Most wrong answers" counts only questions, so it is less hurt. We report this as it came
out; we did not change the default rules or the packs to improve it. An optional rule that ranks roots by evidence
does better on this test; see "Option: rank roots by evidence" below, with held-out seeds.

### Option: rank roots by evidence (`--rank top`)
Most wrong roots on the six packs were **extra roots from random slips**: two slips on an unrelated skill make it a
second "likely" root. So we tried ranking roots by evidence: the number of distinct wrong options counted under a
root (on the root and on the weak skills above it). We tried every variant below, chose one on **seeds 1-3 only**,
wrote the choice down, and only then ran **seeds 4-5 once** (held out). The data generator was not changed.
Every variant, including the ones that did worse, is in `docs/results/ranking_study_all_packs.txt` and
`docs/results/ranking_study_fractions.txt` (`python scripts/ranking_study.py --db ...`):
- A1 top root only (chosen: highest "found" on six packs, seeds 1-3); A2 top 2 when the second has 80% of the
  evidence; A3 the same at 50%; A4 top of all roots, only if it is likely; A5 = A4 with a close second;
- B1 "likely" needs evidence on 2 or more skills; B2 "likely" needs 3 or more distinct wrong options (both made
  "found" worse on their own); A1 + B2 and A4 + B2 (fewer wrong roots, but fewer found).

**Main numbers: held-out seeds 4-5** (full quiz; copied from `docs/results/ranking_study_*.txt`). The default rule is
what the tool uses; `--rank top` is an option. The made-up students favour ranking, so this is not proof for a real
classroom.

<!-- heldout:start -->
| Held-out seeds 4-5 | Found | Wrong root | Not sure |
|---|---|---|---|
| Fractions, default rule | 70.8% | 24.2% | 5.0% |
| Fractions, with --rank top | 83.8% | 11.2% | 5.0% |
| Fractions, simple count (most wrong answers) | 75.0% | 25.0% | - |
| Six packs, default rule | 24.8% | 66.6% | 8.6% |
| Six packs, with --rank top | 58.9% | 32.5% | 8.6% |
| Six packs, simple count (most wrong answers) | 45.8% | 54.2% | - |
<!-- heldout:end -->

Design and held-out seeds, full quiz, found / wrong / not sure (simple method: found / wrong):

<!-- design:start -->
| Test | Current rule (default) | `--rank top` (A1) | Most wrong answers |
|---|---|---|---|
| All six packs, design seeds 1-3 | 25.8% / 65.6% / 8.6% | 60.8% / 30.6% / 8.6% | 45.7% / 54.3% |
| All six packs, held-out seeds 4-5 | 24.8% / 66.6% / 8.6% | 58.9% / 32.5% / 8.6% | 45.8% / 54.2% |
| Fractions only, design seeds 1-3 | 72.1% / 21.9% / 6.0% | 82.2% / 11.8% / 6.0% | 74.6% / 25.4% |
| Fractions only, held-out seeds 4-5 | 70.8% / 24.2% / 5.0% | 83.8% / 11.2% / 5.0% | 75.0% / 25.0% |
<!-- design:end -->

**On the held-out seeds, `--rank top` finds the planted root more often than the simple method** on all six packs
and on fractions only, and names fewer wrong roots. With follow-up questions on a **short quiz** (1 question per skill,
held-out seeds 4-5, budgets 0 and 3; `docs/results/baseline_*_rank_top_heldout.txt`), the picture is mixed:

<!-- rankshort:start -->
| Test | Budget | `--rank top` found / wrong / not sure | Most wrong answers found / wrong |
|---|---|---|---|
| All six packs | 0 | 6.1% / 13.2% / 80.7% | 16.9% / 83.0% |
| All six packs | 3 | 28.2% / 29.2% / 42.6% | 25.9% / 74.0% |
| Fractions only | 0 | 4.0% / 1.2% / 94.8% | 54.4% / 43.1% |
| Fractions only | 3 | 67.7% / 14.2% / 18.1% | 71.2% / 26.2% |
<!-- rankshort:end -->

Read these numbers with care:
- The made-up students get mostly wrong answers on **every skill that needs the planted root**, which is exactly the
  evidence the ranking counts, so **this test favours ranking**. It does not prove results in a real classroom.
- `--rank top` keeps one likely root per student and lists the others as "weaker". A student with two real gaps then
  gets only one named, so **the default is still the original rule** (`--rank all`); `rootgap diagnose`, `next` and
  `baseline` take `--rank top` or `--rank close`. The tables above this section use the default rule.
- Ties are broken by skill id, which is arbitrary.

## Do follow-up questions help?
Our rules can say "not sure yet" and ask one more question; "most wrong answers" cannot. So we tested whether follow-up
questions give the graph an advantage (fraction pack; all-pack numbers below). Each made-up student has a hidden
answer sheet for all 36 questions. The quiz shows
part of it, and each extra question reveals one more answer. Both methods get the same budget of 0, 1, 2 or 3 extra
questions (a cap: a method with nothing to ask stops).
- **Root Gap Finder** asks the question `rootgap next` shows first (it asks nothing when it already has a likely root).
- **Most wrong answers** asks an unanswered question on the skill with the most wrong answers so far (ties by id; skips a
  skill with no question left; asks nothing before it has seen a wrong answer), then recounts.
- **Full quiz** = the setup above: all 36 answers are shown, so there is nothing to ask and every budget gives the old numbers.
- **Short quiz** = 1 question per skill (12 questions) shown, the other 24 hidden.
- *Accuracy when committing* = found / (found + wrong). Average of 5 seeds x 240 made-up students. The two methods do not
  commit on the same students: the baseline always names a skill, ours sometimes says "not sure yet".

Run it: `rootgap baseline --db data/fractions.rl --seed 1 --seeds 5 --followups 3`

**Full quiz** (nothing left to ask, same at every budget)

| Method | Found | Wrong | Not sure | Accuracy when committing |
|---|---|---|---|---|
| Root Gap Finder | 71.6% | 22.8% | 5.6% | 75.8% |
| Most wrong answers | 74.8% | 25.2% | - | 74.8% |

**Short quiz** (12 questions shown)

| Budget | Method | Found | Wrong | Not sure | Accuracy when committing | Extra questions asked per student |
|---|---|---|---|---|---|---|
| 0 | Root Gap Finder | 3.5% | 1.5% | 95.0% | 70.0% | 0.00 |
| 0 | Most wrong answers | 51.8% | 46.2% | - | 52.8% | 0.00 |
| 1 | Root Gap Finder | 37.8% | 8.8% | 53.5% | 81.2% | 0.95 |
| 1 | Most wrong answers | 51.8% | 46.2% | - | 52.8% | 0.98 |
| 2 | Root Gap Finder | 49.1% | 13.5% | 37.4% | 78.4% | 1.62 |
| 2 | Most wrong answers | 51.8% | 46.2% | - | 52.8% | 1.96 |
| 3 | Root Gap Finder | 62.2% | 17.8% | 20.1% | 77.8% | 2.15 |
| 3 | Most wrong answers | 69.1% | 28.9% | - | 70.5% | 2.79 |

What this says, plainly:
- **The baseline finds the planted root more often at every budget** (full quiz 74.8% vs 71.6%; short quiz 51.8% vs 3.5%,
  37.8%, 49.1% at budgets 0 to 2, and 69.1% vs 62.2% at budget 3). On "found", the graph does not win and does not tie.
- **When it does commit, ours is more often right**: 70.0% to 81.2% against 52.8% to 70.5% on the short quiz, and 75.8%
  vs 74.8% on the full quiz. It gets there by saying "not sure yet" (95% at budget 0, 20% at budget 3), so the comparison
  is not like for like: the baseline never holds back. This table does not say who is better on the same set of students.
- Follow-up questions clearly help our method (found 3.5% -> 62.2% over 3 questions), using fewer extra questions than the baseline.
- The baseline is flat from budget 0 to 2 because of its own rule: more answers on its leading skill can only keep that
  skill in front, so its pick changes only when the skill runs out of questions (budget 3). A different baseline rule might
  do better.
- The data is **made up**, the test assumes **our own skill map**, and it **does not prove** results in a real classroom.
  The rules above were fixed before the first run and nothing was tuned.

**All six packs, short quiz** (1 question per skill = 45 shown; `docs/results/baseline_all_packs.txt`):

<!-- allshort:start -->
| Budget | Method | Found | Wrong | Not sure | Accuracy when committing |
|---|---|---|---|---|---|
| 0 | Root Gap Finder | 5.4% | 14.3% | 80.3% | 27.4% |
| 0 | Most wrong answers | 16.7% | 83.3% | - | 16.7% |
| 3 | Root Gap Finder | 20.2% | 37.9% | 42.0% | 34.7% |
| 3 | Most wrong answers | 25.7% | 74.2% | - | 25.7% |
<!-- allshort:end -->

Here too the baseline finds the planted root more often. Ours is right more often when it commits, but it commits
much less, and both methods are weak on this larger made-up test.

## Data and sources
Full details, with what we opened and when: `docs/SOURCES.md`.

**Curriculum anchors (CCSS Math).** Skills carry an optional anchor in four columns of `skills.csv`
(`anchor_framework`, `anchor_code`, `anchor_text`, `anchor_status`), shown in the evidence path as for example
"CCSS Math 5.NF.1". The shipped packs use the **Common Core State Standards for Mathematics**. We checked every code
against the official Mathematics Standards PDF from corestandards.org and wrote short paraphrases in our own words; the
skill-to-standard mapping is our own reading ("Closest match" where it is partial). Licence: the CCSS Public License
(read in the Internet Archive's copy of the official page, because the live site has no licence page now), which asks
for this notice:

© Copyright 2010. National Governors Association Center for Best Practices and Council of Chief State School Officers.
All rights reserved.

**Misconception references** (`evidence_ref`, `evidence_status` in `misconceptions.csv`). **Verified** means we opened
the source and read that it reports the misconception: Siegler, Fazio, Bailey & Zhou (2013) for whole number bias (M02,
M03), and Nurussama & Hermanto (2022), a small study of 3 grade-5 students in Indonesia, for adding numerators and denominators (M01,
M19). **Unverified** means we could not open it (publisher pages refused automated access): Ni & Zhou (2005), Stafylidou &
Vosniadou (2004), the NFER page on adding fractions, and the KU Leuven paper on gap thinking and reverse bias
(González-Forte et al. 2020; not mapped, because our items cannot tell those strategies apart). `rootgap check` refuses
"verified" without a URL. A reference shows that a misconception exists; it **does not prove** that picking our option
means a student has it, and it does not prove our option-to-misconception mapping.

**New packs.** The algebra, trigonometry and complex-number packs are **author-written, not teacher-reviewed**. Their
misconceptions are named from common teaching knowledge; only two algebra ones carry a reference (Booth 1988), marked
**unverified** because we did not open it. Their CCSS anchors were checked against the official PDF like the others.

**Students.** All student data is **made up**: the 10-student demo and the four classes (fixed seeds, planted
profiles). The mix of profiles makes **no claim** about the real prevalence of any gap or misconception.

**Eedi reference layer.** Eedi Misconceptions Graph v1.0 by Eedi, CC BY 4.0, filtered by us. Licence checked on Eedi's own
page and in the dataset's LICENSE; we keep only fraction and decimal constructs (2,048 of 19,294 rows) from a fixed
revision, in a separate store. Full-text search proposes up to three Eedi misconceptions per pack misconception; they are
leads only, and none counts until the pack author sets `confirmed` to yes (none is confirmed yet). See
`reference/eedi/NOTICE.md`. Eedi's Kaggle competition data (non-commercial) is not used.

## Skill packs
For review, `docs/review/option_misconception_table.csv` lists every option of every question with the misconception
it is linked to and the skill that misconception hinders (`python scripts/option_table.py`; a test keeps it current).
Counted from the files by `python scripts/pack_table.py` (a test checks that this table matches):

<!-- packs:start -->
| Pack | Skills | Questions | Misconceptions | Needs | Status |
|---|---|---|---|---|---|
| `packs/fractions` | 12 | 36 | 26 | - | draft, not teacher-reviewed |
| `packs/decimals` | 5 | 10 | 7 | - | draft, not teacher-reviewed |
| `packs/percent` | 4 | 13 | 7 | fractions, decimals | draft, not teacher-reviewed |
| `packs/algebra` | 10 | 30 | 34 | fractions | author-written, not teacher-reviewed |
| `packs/trig` | 8 | 24 | 20 | fractions, decimals, percent, algebra | author-written, not teacher-reviewed |
| `packs/complex` | 6 | 18 | 15 | fractions, algebra, trig | author-written, not teacher-reviewed |
| **All 6 packs** | **45** | **131** | **109** | | |
<!-- packs:end -->

All packs load with the same commands and no code change, in the order above (each needs only earlier ones).
`rootgap check --pack packs/<name>` also checks the links into earlier packs. See `docs/PACK_GUIDE.md` to write your own.
Code is MIT. The packs are proposed CC BY 4.0.

## Tests
`python -m pytest`. Every feature was written test first. Tests build tiny made-up packs for each diagnosis rule and also
check the demo class, the second pack, the web handlers (including HTML escaping), and that the shipped store matches the code.

## What we used
- **Relate** (`relate-db==1.5.0`) - the graph database. The official `relate` and `relate-python` skills are kept in
  `.claude/skills/` under Apache License 2.0; see `.claude/skills/NOTICE.md` and `.claude/skills/LICENSE-relate`.
- **pytest** for tests. Everything else is the Python standard library.
- **Eedi Misconceptions Graph v1.0** by Eedi, CC BY 4.0, filtered by us (`reference/eedi/`), as a reference layer only.
- **AI tools:** Claude (Anthropic) wrote the draft skill packs, the made-up classes, and helped write the code and docs,
  test first (see `CLAUDE.md` for the rules it followed and `docs/HANDOVER.md` for how the project started). It is not
  used at runtime.
- **Demo video** (`video/`): Remotion and Playwright, with captions on screen and a soft background sound generated by script
  (`video/scripts/make-ambient.py`, sine-wave chords, no recorded music). See `video/README.md`.
- **CCSS Math** codes as curriculum anchors (Common Core State Standards Initiative, Public License; notice above).
- **Inter** typeface by The Inter Project Authors (Rasmus Andersson), SIL Open Font License 1.1, bundled locally for the
  web page and the video: one variable latin file, `rootgap/static/fonts/inter-latin-wght-normal.woff2`, taken from the
  npm package `@fontsource-variable/inter` 5.3.1. The licence is kept next to it in `rootgap/static/fonts/LICENSE`. No
  font or anything else is loaded from the internet; the page falls back to system fonts if the file cannot load.

## Roadmap (not done)
- Teacher review of all packs and of their CCSS mapping; more questions per skill.
- Other curriculum frameworks can be added through the anchor columns.
- Browser demo with Relate's browser mode: untested, so left out (the diagnosis is Python and we did not rewrite for it).
- A way to record a teacher's own question and answer as evidence, not only a skill suggestion.
- Real-classroom trial with consent; the baseline above cannot show this.
- Open the four unverified references by hand and update their status.
- Gap thinking and reverse bias: add comparison items such as 3/4 vs 5/6 that separate these strategies (this changes
  the fraction pack, so the baseline would have to be re-run and reported again).
- Tell guessing apart from a real gap (for example, flag a very low or very scattered score before naming a root).
- Decide the default rule: `--rank top` names fewer extra roots on made-up data but hides a second real gap; test it
  with a teacher before making it the default.
- Confirm or reject the Eedi candidate links by hand; check the printed plan page in a real browser.
