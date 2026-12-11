"""Question search: a teacher types a question, we suggest up to 3 skills, the teacher confirms one.

Raw text never reaches the Relate full-text index (a bare '+' or '(' is a syntax error there).
We first turn the question into plain lower-case words, then query with those words only.
"""
import re
from dataclasses import dataclass, field

from . import db as rdb
from .text import stem, words

FRACTION = re.compile(r"(\d+)\s*/\s*(\d+)")
DECIMAL = re.compile(r"\d+\.\d+")
MIXED = re.compile(r"\d+\s+\d+\s*/\s*\d+")
PLUS = re.compile(r"(?<=[\d)])\s*\+\s*(?=[\d(])")
MINUS = re.compile(r"(?<=[\d)])\s*[-\u2212\u2013\u2014]\s*(?=[\d(])")
TIMES = re.compile(r"(?<=[\d)])\s*[x\u00d7*]\s*(?=[\d(])")
LETTER = re.compile(r"(?<![a-z])[a-z](?![a-z])")       # a single-letter unknown such as x in "3x - 4 = 11"
SQUARED = re.compile(r"\^\s*2|squared")
TRIG = re.compile(r"\b(sin|cos|tan)\b")

# word -> words sent to the index (the word itself is kept when it is also in a skill's keywords)
WORD_MAP = {
    "plus": ["add"], "sum": ["add"], "total": ["add"], "addition": ["add"],
    "jumlah": ["jumlah", "add"], "menjumlah": ["jumlah", "add"], "tambah": ["add"], "penjumlahan": ["jumlah", "add"],
    "minus": ["subtract"], "difference": ["subtract"], "subtraction": ["subtract"],
    "kurang": ["kurang", "subtract"], "mengurang": ["kurang", "subtract"], "pengurangan": ["kurang", "subtract"],
    "selisih": ["subtract"],
    "times": ["multiply"], "product": ["multiply"], "multiplication": ["multiply"],
    "kali": ["kali", "multiply"], "perkalian": ["kali", "multiply"], "mengalikan": ["kali", "multiply"],
    "kalikan": ["kali", "multiply"],
    "bigger": ["bigger", "compare"], "larger": ["larger", "compare"], "smaller": ["smaller", "compare"],
    "greater": ["greater", "compare"], "less": ["less", "compare"], "biggest": ["bigger", "compare"],
    "smallest": ["smaller", "compare"], "order": ["order", "compare"],
    "besar": ["besar", "compare"], "kecil": ["kecil", "compare"], "banding": ["compare"],
    "membandingkan": ["compare"],
    "sederhanakan": ["sederhanakan", "simplify"], "menyederhanakan": ["sederhanakan", "simplify"],
    "reduce": ["simplify"], "simplest": ["simplify"],
    "lcm": ["lcm", "common", "multiple"], "kpk": ["kpk", "common", "multiple"],
}
STOPWORDS = {
    "a", "an", "and", "or", "not", "the", "is", "are", "of", "to", "in", "on", "for", "with", "what", "which",
    "how", "many", "much", "does", "do", "as", "than", "that", "this", "it", "find", "write", "student", "answer",
    "wrong", "gets", "get", "question", "solve", "calculate", "whats", "equal", "equals",
    "apa", "adalah", "dan", "atau", "yang", "berapa", "dari", "ke", "di", "ini", "itu", "hasil", "dengan",
}
# "equal" is a stopword on purpose: it appears in nearly every question ("what is equal to ...").


@dataclass
class Normalized:
    words: list = field(default_factory=list)


@dataclass
class Suggestion:
    skill_id: str
    name: str
    score: float


@dataclass
class SearchResult:
    words: list
    suggestions: list
    show_all: bool
    all_skills: list      # [{"id","name"}], always filled so the caller can show the full list


@dataclass
class Context:
    skill_id: str
    name: str
    earlier: list         # [{"id","name","depth"}], closest first
    questions: list       # [{"id","text"}]


def normalize(text):
    """Plain, lower-case, letters-only words for the index. No digits, signs or brackets get through."""
    t = (text or "").lower()
    fractions = FRACTION.findall(t)
    out = []
    if PLUS.search(t) or MINUS.search(t):
        out += ["add", "subtract"]
    times = bool(TIMES.search(t))
    tokens = []
    for w in words(t):
        if len(w) < 2 or w in STOPWORDS:
            continue
        tokens += WORD_MAP.get(w, [w])
    out += tokens
    if times or "multiply" in tokens:
        out.append("multiply")
        rest = FRACTION.sub(" ", t)
        if len(fractions) == 1 and re.search(r"\d+", rest):
            out += ["whole", "number"]
    out += equation_words(t)
    if DECIMAL.search(t):
        out.append("decimal")
    if MIXED.search(t):
        out += ["mixed", "number"]
    if len(fractions) >= 2:
        out += ["same" if len({d for _, d in fractions}) == 1 else "different", "denominator"]
    seen, result = set(), []
    for w in (stem(w) for w in out):
        if w not in seen and w not in ("and", "or", "not"):
            seen.add(w)
            result.append(w)
    return Normalized(result)


def equation_words(t):
    """Words for an equation or inequality in one letter, taken from the skill names they match:
    "x + 5 = 12" -> equation, step (One- and two-step equations); "5x + 2 = 3x + 10" -> equation, both, side."""
    sides = re.split(r"<=|>=|=|<|>", TRIG.sub(" ", t))
    if len(sides) < 2:
        return []
    letters = [set(LETTER.findall(side)) - {"a", "i"} for side in sides]
    if not any(letters):
        return []
    found = ["inequality"] if re.search(r"[<>]", t) else ["equation"]
    if SQUARED.search(t):
        return found + ["quadratic"]
    if TRIG.search(t):
        return found
    if len([s for s in letters if s]) > 1:
        return found + ["both", "side"]
    return found + ["step"]


def list_skills(db):
    return [{"id": r["id"], "name": r["name"]} for r in
            rdb.run(db, "MATCH (s:Skill) RETURN s.id AS id, s.name_en AS name ORDER BY id")]


def search(db, text, limit=3):
    """Up to `limit` skills for a teacher's question, best first. Never raises on odd text."""
    n = normalize(text)
    every = list_skills(db)
    if not n.words:
        return SearchResult([], [], True, every)
    q = " ".join(n.words)
    score = {}
    for r in rdb.run(db, "CALL db.index.fulltext.queryNodes('skill_text', $q) YIELD node, score "
                         "RETURN node.id AS id, score", {"q": q}):
        score[r["id"]] = score.get(r["id"], 0.0) + r["score"]
    best_question = {}
    for r in rdb.run(db, "CALL db.index.fulltext.queryNodes('question_text', $q) YIELD node, score "
                         "MATCH (node)-[:TESTS]->(s:Skill) RETURN s.id AS id, score", {"q": q}):
        best_question[r["id"]] = max(best_question.get(r["id"], 0.0), r["score"])
    for sid, sc in best_question.items():          # the best-matching question only: a skill with many similar
        score[sid] = score.get(sid, 0.0) + 0.3 * sc     # questions should not win on numbers; wording counts less
    names = {s["id"]: s["name"] for s in every}
    ranked = sorted(score.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    suggestions = [Suggestion(sid, names[sid], round(sc, 3)) for sid, sc in ranked]
    return SearchResult(n.words, suggestions, not suggestions, every)


def skill_context(db, skill_id):
    """What the teacher sees after confirming a skill: the earlier skills to check, and the pack's questions."""
    rows = rdb.run(db, "MATCH (s:Skill {id:$id}) RETURN s.name_en AS name", {"id": skill_id})
    if not rows:
        return None
    earlier = rdb.run(db, "MATCH p = (s:Skill {id:$id})-[:REQUIRES*1..]->(d:Skill) "
                          "RETURN d.id AS id, d.name_en AS name, min(length(p)) AS depth ORDER BY depth, id",
                      {"id": skill_id})
    questions = rdb.run(db, "MATCH (q:Question)-[:TESTS]->(:Skill {id:$id}) RETURN q.id AS id, q.text AS text ORDER BY id",
                        {"id": skill_id})
    return Context(skill_id, rows[0]["name"], earlier, questions)
