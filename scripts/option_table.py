"""Audit table: every option of every pack with its misconception and the skill that misconception hinders.

    python scripts/option_table.py            # writes docs/review/option_misconception_table.csv
    python scripts/option_table.py --stdout   # prints it instead

Read straight from packs/*/ (no store needed), so it always matches the files.
"""
import csv
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rootgap.pack import read_pack  # noqa: E402

PACK_ORDER = ["fractions", "decimals", "percent", "algebra", "trig", "complex"]
COLUMNS = ["pack", "question_id", "question_text", "option", "option_text", "correct", "misconception_id",
           "misconception", "hinders_skill"]
OUT = os.path.join(ROOT, "docs", "review", "option_misconception_table.csv")


def rows():
    every_misc = {}
    packs = {name: read_pack(os.path.join(ROOT, "packs", name)) for name in PACK_ORDER}
    for p in packs.values():
        every_misc.update({m["id"]: m for m in p.misconceptions})     # cross-pack links point into earlier packs
    for name in PACK_ORDER:
        p = packs[name]
        questions = {q["id"]: q for q in p.questions}
        for o in sorted(p.options, key=lambda o: (o["question_id"], o["label"])):
            m = every_misc.get(o["misconception_id"] or "", {})
            yield {"pack": name, "question_id": o["question_id"], "question_text": questions[o["question_id"]]["text"],
                   "option": o["label"], "option_text": o["text"],
                   "correct": "yes" if str(o["is_correct"]).strip() in ("1", "True", "true") else "no",
                   "misconception_id": o["misconception_id"] or "", "misconception": m.get("description", ""),
                   "hinders_skill": m.get("hinders_skill_id", "")}


def table():
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows())
    return out.getvalue()


if __name__ == "__main__":
    text = table()
    if "--stdout" in sys.argv:
        print(text, end="")
    else:
        os.makedirs(os.path.dirname(OUT), exist_ok=True)
        with open(OUT, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print(f"wrote {OUT} ({text.count(chr(10)) - 1} rows)")
