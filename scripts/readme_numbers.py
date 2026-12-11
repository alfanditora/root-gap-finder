"""Rebuild every result table in README.md from the saved runs in docs/results (numbers are copied, never typed).

    python scripts/readme_numbers.py           # rewrite the marked blocks in README.md
    python scripts/readme_numbers.py --check   # exit 1 if README.md is out of date

Each table sits between <!-- name:start --> and <!-- name:end -->. A test runs --check.
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "docs", "results")
README = os.path.join(ROOT, "README.md")
PCT = r"(\d+\.\d%|-)"


def read(name):
    with open(os.path.join(RESULTS, name), encoding="utf-8") as f:
        return f.read()


def study(name):
    """{(section, method): [percent, ...]} from a saved ranking study; sections design (seeds 1-3) and heldout (4-5)."""
    text = read(name)
    out = {}
    for part, sec in ((text.split("Design seeds 1-3")[1].split("Held-out")[0], "design"),
                      (text.split("Held-out seeds 4-5")[1], "heldout")):
        for line in part.splitlines():
            pct = re.findall(r"\d+\.\d%", line)
            for key, prefix in (("current", "current:"), ("top", "A1 top"), ("simple", "Most wrong answers")):
                if line.startswith(prefix):
                    out[(sec, key)] = pct[:2] if key == "simple" else pct[:3]
    return out


def baseline(name, quiz, budget):
    """(ours [found, wrong, not sure, accuracy], simple [found, wrong, accuracy]) for one quiz and budget."""
    text = read(name)
    part = text.split("Short quiz")[0] if quiz == "full" else text.split("Short quiz")[1]
    m = re.search(rf"budget {budget} Root Gap Finder\s+{PCT}\s+{PCT}\s+{PCT}\s+{PCT}.*\n\s+Most wrong answers\s+"
                  rf"{PCT}\s+{PCT}\s+-\s+{PCT}", part)
    return list(m.groups()[:4]), list(m.groups()[4:])


def blocks():
    b = {}
    lines = ["| Held-out seeds 4-5, made-up students | Found | Wrong root | Not sure | Simple count (most wrong answers): found / wrong |",
             "|---|---|---|---|---|"]
    for name, label in (("ranking_study_fractions.txt", "Fractions"), ("ranking_study_all_packs.txt", "Six packs")):
        r = study(name)
        for key, rule in (("current", "default rule"), ("top", "--rank top")):
            lines.append(f"| {label}, {rule} | {' | '.join(r[('heldout', key)])} | {' / '.join(r[('heldout', 'simple')])} |")
    b["glance"] = lines

    ours, simple = baseline("baseline_all_packs.txt", "full", 0)
    b["allpacks"] = ["| Method | Found | Wrong | Not sure |", "|---|---|---|---|",
                     f"| Root Gap Finder | {' | '.join(ours[:3])} |", f"| Most wrong answers | {' | '.join(simple[:2])} | - |"]

    lines = ["| Held-out seeds 4-5 | Found | Wrong root | Not sure |", "|---|---|---|---|"]
    for name, label in (("ranking_study_fractions.txt", "Fractions"), ("ranking_study_all_packs.txt", "Six packs")):
        r = study(name)
        lines += [f"| {label}, default rule | {' | '.join(r[('heldout', 'current')])} |",
                  f"| {label}, with --rank top | {' | '.join(r[('heldout', 'top')])} |",
                  f"| {label}, simple count (most wrong answers) | {' | '.join(r[('heldout', 'simple')])} | - |"]
    b["heldout"] = lines

    lines = ["| Test | Current rule (default) | `--rank top` (A1) | Most wrong answers |", "|---|---|---|---|"]
    for name, label in (("ranking_study_all_packs.txt", "All six packs"), ("ranking_study_fractions.txt", "Fractions only")):
        r = study(name)
        for sec, seeds in (("design", "design seeds 1-3"), ("heldout", "held-out seeds 4-5")):
            lines.append(f"| {label}, {seeds} | {' / '.join(r[(sec, 'current')])} | {' / '.join(r[(sec, 'top')])} | "
                         f"{' / '.join(r[(sec, 'simple')])} |")
    b["design"] = lines

    lines = ["| Test | Budget | `--rank top` found / wrong / not sure | Most wrong answers found / wrong |", "|---|---|---|---|"]
    for name, label in (("baseline_all_packs_rank_top_heldout.txt", "All six packs"),
                        ("baseline_fractions_rank_top_heldout.txt", "Fractions only")):
        for budget in (0, 3):
            ours, simple = baseline(name, "short", budget)
            lines.append(f"| {label} | {budget} | {' / '.join(ours[:3])} | {' / '.join(simple[:2])} |")
    b["rankshort"] = lines

    lines = ["| Budget | Method | Found | Wrong | Not sure | Accuracy when committing |", "|---|---|---|---|---|---|"]
    for budget in (0, 3):
        ours, simple = baseline("baseline_all_packs.txt", "short", budget)
        lines += [f"| {budget} | Root Gap Finder | {' | '.join(ours)} |",
                  f"| {budget} | Most wrong answers | {simple[0]} | {simple[1]} | - | {simple[2]} |"]
    b["allshort"] = lines
    return {k: "\n".join(v) + "\n" for k, v in b.items()}


def among_seed1():
    """'planted root among the likely roots' for seed 1, six packs, e.g. '66.3%'."""
    return re.search(r"planted root among the likely roots\s+\d+ \(\s*(\d+\.\d%)\)", read("baseline_all_packs_seed1.txt")).group(1)


def render(text):
    for name, body in blocks().items():
        start, end = f"<!-- {name}:start -->", f"<!-- {name}:end -->"
        if start not in text or end not in text:
            raise SystemExit(f"README.md has no {start} ... {end} block")
        head, rest = text.split(start, 1)
        text = head + start + "\n" + body + end + rest.split(end, 1)[1]
    return re.sub(r"(among our likely roots for )\d+\.\d%( of the seed-1)", rf"\g<1>{among_seed1()}\g<2>", text)


if __name__ == "__main__":
    with open(README, encoding="utf-8") as f:
        old = f.read()
    new = render(old)
    if "--check" in sys.argv:
        sys.exit(0 if new == old else 1)
    with open(README, "w", encoding="utf-8") as f:
        f.write(new)
    print("README.md numbers rebuilt from docs/results" if new != old else "README.md already up to date")
