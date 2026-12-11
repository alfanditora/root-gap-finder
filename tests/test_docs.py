import os
import re

from conftest import ROOT


def read(name):
    return open(os.path.join(ROOT, name), encoding="utf-8").read()


def test_readme_has_the_required_honest_statements():
    t = read("README.md").lower()
    assert "unreviewed draft" in t and "teacher" in t
    assert "made up" in t and "own skill map" in t and "does not prove" in t
    assert "eedi" in t and "pathway" in t or "math academy" in t          # prior art, not claimed as new
    assert "relate-db==1.5.0" in t and "requirements.txt" in t
    assert "claude" in t                                                 # AI tools used to build it
    assert "no api key" in t or "no api keys" in t


def test_readme_covers_storage_setup_and_every_command():
    t = read("README.md")
    assert ".rl" in t and "single file" in t.lower()
    for cmd in ("load", "check", "answers", "diagnose", "next", "groups", "search", "baseline", "serve"):
        assert f"rootgap {cmd}" in t, cmd
    assert "pytest" in t and "python -m venv" in t
    assert "Same score, different gap" in t


def test_readme_lists_relate_features_and_third_party_tools():
    t = read("README.md")
    for feature in ("shortestPath", "fulltext", "UNWIND", "constraint", "read-only"):
        assert feature.lower() in t.lower(), feature
    assert "relate-db" in t and "pytest" in t


def test_licence_files():
    assert "MIT License" in read("LICENSE")
    assert os.path.exists(os.path.join(ROOT, ".claude", "skills", "LICENSE-relate"))
    assert "NOTICE" in read("README.md") or "LICENSE-relate" in read("README.md")


def test_requirements_pin_and_no_secrets():
    assert "relate-db==1.5.0" in read("requirements.txt")
    pattern = re.compile(r"(api[_-]?key|secret|token)\s*[=:]\s*['\"]?[A-Za-z0-9_\-]{16,}", re.I)
    for folder in ("rootgap", "scripts", "tests", "packs", "examples", "docs"):
        for dirpath, _, files in os.walk(os.path.join(ROOT, folder)):
            for f in files:
                if f.endswith((".py", ".csv", ".md")):
                    assert not pattern.search(open(os.path.join(dirpath, f), encoding="utf-8").read()), f


def test_no_real_names_in_the_demo_class():
    codes = {line.split(",")[0] for line in read("examples/class_demo.csv").splitlines()[1:]}
    assert all(re.fullmatch(r"S\d{3}", c) for c in codes)


def test_readme_reports_the_follow_up_study_honestly():
    t = read("README.md")
    section = t.split("## Do follow-up questions help?")[1].split("\n## ")[0]
    low = section.lower()
    assert "accuracy when committing" in low and "short quiz" in low and "full quiz" in low
    assert "rootgap baseline" in section and "--followups" in section
    assert "made up" in low and "own skill map" in low and "does not prove" in low
    assert "nothing was tuned" in low or "not tuned" in low
    assert "most wrong answers" in low and ("finds the planted root more often" in low or "baseline wins" in low)
    assert "62.2%" in section and "69.1%" in section          # the real budget-3 short-quiz numbers


def section(text, title):
    assert f"## {title}" in text, title
    return text.split(f"## {title}")[1].split("\n## ")[0]


def test_readme_has_use_cases_for_the_new_commands():
    t = read("README.md")
    s = section(t, "Use cases")
    for cmd in ("rootgap plan --class 6A", "rootgap retest", "rootgap quiz suggest", "rootgap quiz add"):
        assert cmd in s, cmd
    for cmd in ("plan", "retest", "quiz", "eedi"):
        assert f"rootgap {cmd}" in t, cmd


def test_readme_data_and_sources_is_honest():
    s = section(read("README.md"), "Data and sources")
    low = s.lower()
    assert "CCSS Math" in s and "Public License" in s                  # anchors name their framework and licence
    assert "verified" in low and "unverified" in low
    assert "does not prove" in low and "option" in low                 # a reference is not proof of our mapping
    assert "made up" in low and "prevalence" in low                    # synthetic caveat
    assert "Eedi Misconceptions Graph v1.0 by Eedi, CC BY 4.0, filtered by us" in s
    assert "docs/SOURCES.md" in s


def test_readme_reports_what_the_demo_classes_showed_about_guessers():
    low = read("README.md").lower()
    assert "guesser" in low and "cannot tell" in low


def test_readme_lists_the_new_relate_features():
    t = read("README.md")
    for word in ("ANCHORED_IN", "REPORTED_IN", "IN_CLASS", "INCLUDES", "EediMisconception", "data/classes.rl",
                 "data/eedi.rl"):
        assert word in t, word


LOCAL_WORDS = re.compile(r"\b(Fase|BSKAP|Kurikulum|Capaian|Kelas)\b")


def test_main_docs_tell_a_global_story():
    """No local-curriculum wording in the main story; one roadmap line about other frameworks is allowed."""
    for name in ("README.md", "docs/SOURCES.md", "docs/PACK_GUIDE.md", "video/README.md"):
        assert not LOCAL_WORDS.search(read(name)), name
    t = read("README.md")
    assert "other curriculum frameworks can be added through the anchor columns" in t.lower()
    assert "Ministry" not in t and "ministry" not in t                 # no policy claim at all


def test_ccss_attribution_is_shown():
    notice = ("© Copyright 2010. National Governors Association Center for Best Practices and Council of Chief "
              "State School Officers. All rights reserved.")
    for name in ("README.md", "docs/SOURCES.md"):
        assert notice in read(name).replace("\n", " "), name


def test_scene_2_has_no_policy_claim():
    for name in ("README.md", "docs/SOURCES.md", "video/README.md", "video/src/Video.tsx"):
        text = read(name)
        assert "Panduan Pembelajaran" not in text and "diagnostic assessment" not in text.lower(), name
    assert "Teachers need to see which earlier skill is missing." in read("video/src/Video.tsx")


def test_readme_pack_table_is_generated_from_the_data():
    from rootgap.pack import pack_table
    t = read("README.md")
    start, end = "<!-- packs:start -->", "<!-- packs:end -->"
    assert start in t and end in t
    assert t.split(start)[1].split(end)[0].strip() == pack_table(os.path.join(ROOT, "packs")).strip()


def test_readme_reports_fraction_only_and_all_pack_numbers_from_the_saved_runs():
    t = read("README.md")
    for name in ("baseline_fractions.txt", "baseline_all_packs.txt"):
        saved = read(os.path.join("docs", "results", name))
        full = saved.split("Short quiz")[0]
        ours = re.findall(r"budget 0 Root Gap Finder\s+(\S+)\s+(\S+)\s+(\S+)", full)[0]
        base = re.findall(r"\n\s+Most wrong answers\s+(\S+)\s+(\S+)", full)[0]
        assert f"| {ours[0]} | {ours[1]} | {ours[2]} |" in t, (name, ours)
        assert f"| {base[0]} | {base[1]} |" in t, (name, base)
        assert f"docs/results/{name}" in t
    # the all-pack short-quiz rows (budgets 0 and 3) are copied from the saved run, not typed
    short = read(os.path.join("docs", "results", "baseline_all_packs.txt")).split("Short quiz")[1]
    for b in ("0", "3"):
        o = re.findall(rf"budget {b}\s+Root Gap Finder\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)", short)[0]
        m = re.findall(rf"budget {b}\s+Root Gap Finder.*\n\s+Most wrong answers\s+(\S+)\s+(\S+)\s+-\s+(\S+)", short)[0]
        assert f"| {b} | Root Gap Finder | {o[0]} | {o[1]} | {o[2]} | {o[3]} |" in t, (b, o)
        assert f"| {b} | Most wrong answers | {m[0]} | {m[1]} | - | {m[2]} |" in t, (b, m)


def test_new_packs_are_marked_author_written():
    for name in ("README.md", "docs/SOURCES.md"):
        assert "author-written, not teacher-reviewed" in read(name), name
    t = read("README.md")
    assert "11A" in t and "any country" in t


def test_video_sound_is_generated_by_script_and_documented():
    assert os.path.exists(os.path.join(ROOT, "video", "scripts", "make-ambient.py"))
    assert "background sound generated by script" in read("README.md")
    v = read("video/README.md")
    assert "make-ambient.py" in v and "silent" not in v
    tsx = read("video/src/Video.tsx")
    assert 'staticFile("ambient.wav")' in tsx and "New packs not teacher-reviewed" in tsx


def _study_rows(name):
    """{(section, method): 'found / wrong / not sure'} from a saved ranking study."""
    text = read(os.path.join("docs", "results", name))
    out = {}
    for part, sec in ((text.split("Design seeds 1-3")[1].split("Held-out")[0], "design"),
                      (text.split("Held-out seeds 4-5")[1], "heldout")):
        for line in part.splitlines():
            pct = re.findall(r"\d+\.\d%", line)
            for key, prefix in (("current", "current:"), ("top", "A1 top"), ("simple", "Most wrong answers")):
                if line.startswith(prefix):
                    out[(sec, key)] = " / ".join(pct[:2] if key == "simple" else pct[:3])
    return out


def test_readme_ranking_table_comes_from_the_saved_study():
    t = read("README.md")
    for name, label in (("ranking_study_all_packs.txt", "All six packs"), ("ranking_study_fractions.txt", "Fractions only")):
        rows = _study_rows(name)
        for sec, seeds in (("design", "design seeds 1-3"), ("heldout", "held-out seeds 4-5")):
            row = (f"| {label}, {seeds} | {rows[(sec, 'current')]} | {rows[(sec, 'top')]} | "
                   f"{rows[(sec, 'simple')]} |")
            assert row in t, row
        assert f"docs/results/{name}" in t
    low = t.lower()
    assert "every variant" in low and "favours ranking" in low and "--rank top" in t


REPO = "https://github.com/alfanditora/root-gap-finder"


def test_ready_to_push():
    ignore = read(".gitignore").splitlines()
    for line in (".venv/", "*.rl", "video/node_modules/", "video/out/", ".claude/settings.local.json"):
        assert line in ignore, line
    assert f'repoUrl: "{REPO}"' in read("video/scripts/extract-data.mjs")
    assert "REPO_URL" not in read("video/README.md") and "REPO_URL" not in read("video/scripts/extract-data.mjs")
    assert REPO in read("README.md")
    assert read("LICENSE").startswith("MIT License")


def test_readme_ranked_short_quiz_rows_come_from_the_saved_held_out_runs():
    t = read("README.md")
    for name, label in (("baseline_all_packs_rank_top_heldout.txt", "All six packs"),
                        ("baseline_fractions_rank_top_heldout.txt", "Fractions only")):
        short = read(os.path.join("docs", "results", name)).split("Short quiz")[1]
        for b in ("0", "3"):
            o = re.findall(rf"budget {b}\s+Root Gap Finder\s+(\S+)\s+(\S+)\s+(\S+)", short)[0]
            m = re.findall(rf"budget {b}\s+Root Gap Finder.*\n\s+Most wrong answers\s+(\S+)\s+(\S+)", short)[0]
            row = f"| {label} | {b} | {' / '.join(o)} | {' / '.join(m)} |"
            assert row in t, row


def test_licence_holder():
    assert "Copyright (c) 2026 Alfandito Rais Akbar" in read("LICENSE")


def test_readme_main_held_out_table_labels_both_rules():
    t = read("README.md")
    for name, label in (("ranking_study_fractions.txt", "Fractions"), ("ranking_study_all_packs.txt", "Six packs")):
        rows = _study_rows(name)
        for key, rule in (("current", "default rule"), ("top", "with --rank top")):
            f, w, n = rows[("heldout", key)].split(" / ")
            assert f"| {label}, {rule} | {f} | {w} | {n} |" in t, (label, rule)
        f, w = rows[("heldout", "simple")].split(" / ")
        assert f"| {label}, simple count (most wrong answers) | {f} | {w} | - |" in t, label
    assert "Main numbers: held-out seeds 4-5" in t


def test_readme_visual_explanation_section():
    t = read("README.md")
    part = t.split("## Visual explanation", 1)[1].split("\n## ", 1)[0]
    images = re.findall(r"!\[[^\]]+\]\((assets/screens/[^)]+\.png)\)", part)
    assert 2 <= len(images) <= 3
    for img in images:
        assert os.path.isfile(os.path.join(ROOT, img)), img
    for words in ("How Relate found this", "/map?class=11A", "T04 > A05 > F03"):
        assert words in part, words
    feats = t.split("Relate features we rely on", 1)[1].split("\n\n", 1)[0]
    assert "How Relate found this" in feats and "REQUIRES*0.." in feats


def test_inter_font_is_credited():
    used = read("README.md").split("## What we used", 1)[1].split("\n## ", 1)[0]
    sources = read("docs/SOURCES.md")
    for t in (used, sources):
        assert "Inter" in t and "SIL Open Font License 1.1" in t and "rootgap/static/fonts/LICENSE" in t
    assert os.path.isfile(os.path.join(ROOT, "rootgap", "static", "fonts", "LICENSE"))


def test_readme_results_at_a_glance_is_copied_by_code():
    import subprocess
    import sys
    t = read("README.md")
    start, end = "<!-- glance:start -->", "<!-- glance:end -->"
    assert t.index("## Results at a glance") < t.index("## Visual explanation")
    out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "results_glance.py")],
                         capture_output=True, text=True, check=True).stdout
    assert t.split(start)[1].split(end)[0].strip() == out.strip()
    for name, label in (("ranking_study_fractions.txt", "Fractions"), ("ranking_study_all_packs.txt", "Six packs")):
        rows = _study_rows(name)
        for key, rule in (("current", "default rule"), ("top", "--rank top")):
            f, w, n = rows[("heldout", key)].split(" / ")
            assert f"| {label}, {rule} | {f} | {w} | {n} | {rows[('heldout', 'simple')]} |" in out, (label, rule)


def test_readme_says_which_codes_belong_to_which_demo_and_starts_with_serve():
    t = read("README.md")
    assert "S-codes (S001-S010) belong to the small demo" in t
    assert "11A, 5A, 5B and 6A are the full demo classes" in t
    quick = t.split("## Quick start")[1].split("\n## ")[0]
    assert quick.index("rootgap serve --db data/classes.rl") < quick.index("```\n", quick.index("rootgap serve"))
    first_cmd = [l for l in quick.splitlines() if l.startswith("rootgap ")][0]
    assert first_cmd.startswith("rootgap serve --db data/classes.rl")
    assert t.index("## Quick start") < t.index("## Visual explanation")


def test_readme_result_tables_are_rebuilt_from_the_saved_runs():
    import subprocess
    import sys
    r = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "readme_numbers.py"), "--check"])
    assert r.returncode == 0, "run: python scripts/readme_numbers.py"


def test_readme_says_some_links_fit_loosely():
    first = read("README.md").split("## Read this first")[1].split("\n## ")[0]
    assert "fit only loosely" in first and "docs/review/option_misconception_table.csv" in first
    assert "no teacher has" in first.lower()


def test_readme_states_the_relate_mode_plainly():
    sec = read("README.md").split("## How Relate is used")[1].split("\n## ")[0]
    assert "Relate mode: single file" in sec and "`data/classes.rl`" in sec
    assert "persists" in sec and "back up" in sec
