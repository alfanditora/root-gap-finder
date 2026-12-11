# Pack guide: make a skill pack for another topic

A pack is a folder of five small CSV files (UTF-8). A teacher can edit them in a spreadsheet. Nothing in the
code is specific to fractions: `packs/fractions` and `packs/decimals` load with the same commands.

> The fraction pack is an unreviewed draft written by Claude until a teacher checks it. A pack you write is
> yours to check the same way: ask a teacher before you rely on it.

## The files

| File | Columns | Meaning |
|---|---|---|
| `skills.csv` | `id,name_en,name_id,keywords` | One row per skill. `keywords` are plain lower-case words the question search can match (English and Indonesian, singular or plural both fine). |
| `skills.csv` (optional) | `anchor_framework,anchor_code,anchor_text,anchor_status` | Curriculum anchor. Framework name (`CCSS Math`, or any other), the code as the framework prints it (`5.NF.1`, `A-REI.3`), a short paraphrase in your own words (do not copy the standard), and `verified` (you read the official text) or `unverified`. Fill all four or none. CCSS codes are checked for shape. Shown as "CCSS Math 5.NF.1" in the evidence path. Old packs with `cp_phase,cp_element,cp_ref` still load (see `examples/other_frameworks/`). |
| `requires.csv` | `skill_id,requires_id` | `skill_id` needs `requires_id` first. Point to the *direct* prerequisite only. |
| `misconceptions.csv` | `id,hinders_skill_id,description` | A known wrong idea, and the skill it gets in the way of. The description is shown to the teacher as evidence. |
| `misconceptions.csv` (optional) | `evidence_ref,evidence_status` | A research reference (short citation and URL) and `verified` (you opened it and read the claim) or `unverified`. "Verified" needs a URL. A reference shows the misconception exists; it does not prove your option mapping. |
| `questions.csv` | `id,skill_id,text` | A multiple-choice question that tests one skill. Write the question in plain text (`1/2 + 1/3`). |
| `options.csv` | `id,question_id,label,text,is_correct,misconception_id` | 3 or 4 options per question (`label` A, B, C, D). Exactly one has `is_correct` = 1. A wrong option may name the misconception that picking it suggests; leave `misconception_id` empty for a plain slip. |
| `depends_on.txt` (optional) | one pack folder name per line | Earlier packs this pack builds on (sibling folders, e.g. `fractions`). Then `requires.csv` and `misconceptions.csv` may point to their skill ids, e.g. `P01,F04`. Load the earlier packs first; the loader refuses otherwise. |
| `answers.csv` | `student_code,question_id,label` | Class input, **not part of the pack**. One row per student per question. Use codes (`S001`), never names. |

Ids must be unique inside the pack and should not clash with another pack you load into the same store
(the fraction pack uses `F`, the decimal pack uses `D`, the percent and ratio pack uses `P`).

## Packs that build on other packs
`packs/percent` (4 skills) needs skills from `packs/fractions` and `packs/decimals`: P01 "fraction or decimal as a
percent" requires F04 and D02. Its `depends_on.txt` names both. `rootgap check --pack packs/percent` checks the links
against those packs, and a link to a skill that does not exist there is reported as **dangling**. Load in order:

    rootgap load packs/fractions --db data/all.rl
    rootgap load packs/decimals --db data/all.rl
    rootgap load packs/percent --db data/all.rl

A root can then be found in an earlier pack: wrong answers on percent questions plus on tenths and hundredths point to D02.

## How a wrong answer is counted
- A wrong answer counts against the skill the question tests.
- If the option shows a misconception that hinders a *different* skill, it counts against that skill too.
  This is how a question on a later skill can point to a gap further down.

## Steps
1. Write the five CSV files in `packs/<topic>/`. Aim for 3 or more questions per skill (the decimal pack has 2, enough to show reuse).
2. Check the files: `rootgap check --pack packs/<topic>`
3. Load them: `rootgap load packs/<topic> --db data/<topic>.rl`
4. Check the loaded graph: `rootgap check --db data/<topic>.rl`
5. Load some made-up answers (`rootgap answers my_class.csv --db ...`) and run `rootgap diagnose S001 --db ...`.

## What `rootgap check` reports
- **loop**: skills that depend on themselves through `requires.csv` (the diagnosis needs a map with no loops).
- **no_question**: a skill nobody asks about.
- **correct_count**: a question without exactly one correct option.
- **dangling**: an id that points to something that does not exist (checked on the files; the loader refuses such a pack).
- **duplicate**: the same id twice.
- **anchor**: a half-filled curriculum anchor, a phase that is not A-F, or a `cp_ref` that names no version (year).
- **evidence**: a reference with no status, a status other than verified/unverified, or "verified" without a URL.
- **unanchored** (a warning, not an error): a skill with no curriculum anchor.

## Licence
Packs in this repository are proposed CC BY 4.0. If you adapt ideas from other datasets, check their licence first
(for example, do not use Kaggle competition data that is non-commercial).
