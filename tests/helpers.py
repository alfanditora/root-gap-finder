"""Small helpers that build tiny made-up packs for tests."""
from rootgap.pack import Pack


def tiny_pack(skills, cross=None, questions_per_skill=3):
    """Build a pack from {skill_id: [required skill ids]}.

    Every skill gets questions "<id>1".."<id>3". Each question has options:
      A correct, B wrong (misconception "m<id>" that hinders the same skill),
      C wrong with no misconception,
      D (only if `cross` has the skill) wrong, misconception "x<id>" hindering cross[id].
    """
    cross = cross or {}
    pack = Pack()
    for sid, reqs in skills.items():
        pack.skills.append({"id": sid, "name_en": f"Skill {sid}", "name_id": f"Keterampilan {sid}",
                            "keywords": f"kw{sid.lower()}"})
        for r in reqs:
            pack.requires.append({"skill_id": sid, "requires_id": r})
        pack.misconceptions.append({"id": f"m{sid}", "hinders_skill_id": sid, "description": f"slip on {sid}"})
        if sid in cross:
            pack.misconceptions.append({"id": f"x{sid}", "hinders_skill_id": cross[sid],
                                        "description": f"{sid} wrong because of {cross[sid]}"})
        for n in range(1, questions_per_skill + 1):
            qid = f"{sid}{n}"
            pack.questions.append({"id": qid, "skill_id": sid, "text": f"Question {qid}"})
            opts = [("A", True, ""), ("B", False, f"m{sid}"), ("C", False, "")]
            if sid in cross:
                opts.append(("D", False, f"x{sid}"))
            for label, ok, mis in opts:
                pack.options.append({"id": f"{qid}{label}", "question_id": qid, "label": label,
                                     "text": f"{qid} option {label}", "is_correct": ok,
                                     "misconception_id": mis})
    return pack


def answers_for(code, picks):
    """picks: {question_id: label} -> answer rows."""
    return [{"student_code": code, "question_id": q, "label": l} for q, l in picks.items()]


def all_right(pack, code, wrong=None):
    """Answer every question correctly, except those in `wrong` {question_id: label}."""
    wrong = wrong or {}
    return answers_for(code, {q["id"]: wrong.get(q["id"], "A") for q in pack.questions})
