# Implementation plan

## Product
User: maths teacher (upper primary / junior secondary).
Question: "This student keeps getting it wrong. Which earlier skill should I reteach first?"
Flow: short multiple-choice quiz -> teacher enters answers -> likely root gap or "not sure yet", the evidence path, follow-up questions, class groups with a teacher action.
Demo hook: "Same score, different gap".

## How we work: test first
Write the test, run it and see it fail, then write the code. Each "done when" below is a test written before the feature.
For the web page, test the request handlers first; check the look by hand.

## Repo layout
    rootgap/        db.py  pack.py  check.py  diagnose.py  groups.py  search.py  baseline.py  cli.py  web.py
    packs/fractions/    CSV skill pack
    packs/<second>/     tiny second pack, proves reuse
    examples/class_demo.csv
    data/fractions.rl   prebuilt single-file store for judges
    tests/
    README.md  LICENSE (MIT)  requirements.txt

## Graph
    (:Question)-[:TESTS]->(:Skill)
    (:Question)-[:HAS_OPTION]->(:Option {correct})
    (:Option)-[:REVEALS]->(:Misconception)-[:HINDERS]->(:Skill)
    (:Skill)-[:REQUIRES]->(:Skill)          // a REQUIRES b: b comes first
    (:Student {code})-[:CHOSE {session}]->(:Option)
Uniqueness constraint on `id` (Student: `code`). Storage: one `.rl` file, because it is easy to ship and inspect.

## Skill pack format (CSV, UTF-8)
    skills.csv          id,name_en,name_id,keywords
    requires.csv        skill_id,requires_id
    misconceptions.csv  id,hinders_skill_id,description
    questions.csv       id,skill_id,text
    options.csv         id,question_id,label,text,is_correct,misconception_id
    answers.csv         student_code,question_id,label      (class input, not part of the pack)
Read CSV in Python and load with `UNWIND $rows` + `MERGE`. Loading twice must not duplicate.

## Diagnosis rules (keep them simple and explainable)
1. Per student and skill, count right and wrong from questions that TEST the skill.
   A chosen option whose misconception HINDERS a different skill adds one wrong to that skill.
2. Status: gap (wrong >= 2 and wrong > right); ok (right > 0 and wrong == 0, or right >= 2 and right > wrong);
   unsure (other mixes); untested (no answers).
3. Candidates: gap skills, plus unsure skills with a wrong answer.
4. Roots: candidates with no other candidate anywhere below them along REQUIRES. There can be several.
5. Result "likely" if the root is a gap and all direct prerequisites are ok (or it has none). Otherwise "not sure yet".
6. Follow-up: an unanswered question on an untested or unsure direct prerequisite, else on the root itself.
   If none is left, keep "not sure yet" and tell the teacher to check by hand.
7. Output: root, result, and the evidence path: wrong answer -> misconception -> skill -> prerequisite path -> root.
8. With no candidates, say "no gap found". With no answers, say "not enough answers". Never invent a root.

## Queries (see scripts/verify_relate.py, which runs them)
Roots:

    MATCH (s:Skill) WHERE s.id IN $candidates
      AND NOT EXISTS { MATCH (s)-[:REQUIRES*1..]->(d:Skill) WHERE d.id IN $candidates }
    RETURN s.id

Path (only when top <> root):

    MATCH p = shortestPath((a:Skill {id:$top})-[:REQUIRES*]->(b:Skill {id:$root}))
    RETURN [n IN nodes(p) | n.id] AS path

Pack check, loops (must return nothing):

    MATCH (s:Skill) WHERE EXISTS { MATCH (s)-[:REQUIRES*1..]->(s) } RETURN s.id

The checker also reports: skills with no question, questions without exactly one correct option, dangling ids.

## Class view
Group students by "likely" root and end each group with an action: "Reteach <skill> to these N students: <codes>".
List "not sure yet" students separately with the follow-up question to ask. Never put them in a reteach group.

## Demo class
examples/class_demo.csv (made-up data) must include two students with the same score and different likely roots. Write that test first.

## Baseline test
Show what the graph adds over the obvious method.
- Generate made-up students, each with one planted root gap: questions on that skill and the skills that depend on it are mostly wrong, others mostly right, with some slips and guesses. Fixed random seed.
- Baseline: reteach the skill with the most wrong answers (by TESTS only; ties by id).
- Report for both: how often the planted root is found, wrong root named, and (ours) "not sure yet".
- Report the real numbers, even if the baseline does as well. Do not tune the data to favour us.
- README must say: data is made up, it assumes our own skill map, and it does not prove classroom results.

## Commands
    rootgap load packs/fractions --db data/fractions.rl
    rootgap check --db ...
    rootgap answers examples/class_demo.csv --db ...
    rootgap diagnose S001 --db ...
    rootgap next S001 --db ...
    rootgap groups --db ...
    rootgap search "1/2 + 1/3" --db ...
    rootgap baseline --db ... --seed 1
    rootgap serve --db ...        # local page: enter answers, see diagnosis and groups

## Question search (REQUIRED)
A teacher types their own question; the tool suggests up to 3 skills and the teacher confirms one.
Use a Relate full-text index (`db.index.fulltext.queryNodes`). No embeddings or key.

Tried on 4 Dec (relate-db 1.5.0, 5 sample skills):
- Passing raw text with "+" raises a syntax error. Never pass raw input to the index.
- So turn the question into plain words first (letters only):
  `+` or `-` between fractions -> "add subtract"; `x` or `×` -> "multiply"; bigger/larger/smaller -> "compare";
  two or more fractions -> "same denominators" or "different denominators".
- Also map Indonesian words (jumlah -> add, kurang -> subtract, kali -> multiply, lebih besar -> compare,
  sederhanakan -> simplify). Not tried yet.
- If no words remain, do not query; show the full skill list.
- Index skill names (en, id), skill keywords and pack question text. Put keywords in skills.csv.

Tests to write first: "1/2 + 1/3" -> different-denominator add/subtract first; "2/9 + 4/9" -> same-denominator first;
"3/5 × 4" -> multiply by whole number; "simplify 10/15" -> simplify; "(1/2)!" and "???" -> no error, no suggestion.
These examples guided the rules, so also test with new questions from the teacher. Do not claim accuracy from them.

## Browser demo (trial only)
After all required features pass. 2 hours at most; drop it if it fails.
Relate browser mode is untested and JavaScript, while the diagnosis is Python. Do not rewrite the project for it.

## Draft fraction skills (UNREVIEWED, written by Claude)
Check against the curriculum anchors (CCSS Math) and with a teacher.

| id | Skill | Requires |
|---|---|---|
| F01 | Fraction as equal parts of a whole | |
| F02 | Fractions on a number line | F01 |
| F03 | Multiplication and division facts | |
| F04 | Equivalent fractions | F02, F03 |
| F05 | Common multiples (LCM) | F03 |
| F06 | Simplify fractions | F04, F03 |
| F07 | Compare, same denominator | F01 |
| F08 | Compare, different denominators | F07, F04, F05 |
| F09 | Add/subtract, same denominator | F01 |
| F10 | Add/subtract, different denominators | F09, F04, F05 |
| F11 | Mixed numbers and improper fractions | F02, F09 |
| F12 | Multiply a fraction by a whole number | F09, F03 |

Aim for 3 or more questions per skill. Example misconception: adds numerators and denominators
(1/2 + 1/3 = 2/5), which hinders F10.

## Schedule and "done when"
| By | Work | Done when (tests written first) |
|---|---|---|
| 5 Dec | Repo, fraction pack, loader, checker, diagnose one student with evidence path | Pack loads and passes check; tests pass: single gap, deep gap, two roots, one slip, no answers; draft readable by a teacher |
| 6 Dec | "Not sure yet", follow-ups, class groups with actions | Demo class gets groups, reasons and actions; same-score test passes |
| 7 Dec | Second pack, pack guide, question search | Second pack loads with no code change; search tests pass |
| 8 Dec | Web page, baseline test, then browser trial | FEATURE FREEZE |
| 9 Dec | README, teacher fixes | Fresh clone works by README only |
| 10 Dec | Demo video, 1-2 min, opens with "Same score, different gap" | |
| 11 Dec | Submit | |
Cut rule: not working by end of 8 Dec -> roadmap. Browser demo is cut first.

## Submission checklist (re-check https://relate.devpost.com/rules)
- [ ] Public GitHub repo tagged `relate`
- [ ] Persistent Relate store judges can inspect
- [ ] README: Relate use, storage mode and why, setup, limits
- [ ] Lists of Relate features, third-party tools, AI tools (Claude); keep the skill licence notice
- [ ] No keys committed
- [ ] Title, description, repo link, demo video

## Judging (100)
Relate and connected context 30, functionality 25, usefulness 20, documentation 15, creativity 10.
