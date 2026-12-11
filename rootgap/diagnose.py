"""Find the likely root gap for a student. Rules are in docs/IMPLEMENTATION_PLAN.md, "Diagnosis rules"."""
from dataclasses import dataclass, field

from . import db as rdb

LIKELY, NOT_SURE, WEAKER = "likely", "not_sure", "weaker"
# Optional ranking of likely roots by evidence (rootgap ... --rank):
#   all   = report every likely root (the default, the original rules);
#   top   = keep only the likely root with the most evidence (ties by id); the others become "weaker";
#   close = like top, but also keep a second likely root whose evidence is at least CLOSE_RATIO of the top one.
# Evidence score of a root = number of distinct wrong options counted under it (on the root and the candidate skills
# above it). Chosen on made-up seeds 1-3 and checked on seeds 4-5: see docs/results/ranking_study.txt.
RANKS = ("all", "top", "close")
CLOSE_RATIO = 0.8

# The three Cypher queries that find a likely root. The web page shows these exact strings ("How Relate found this"),
# with the Relate features each one uses, so keep the feature list next to the query when you change it.
ANSWERS_QUERY = (
    "MATCH (st:Student {code:$code})-[c:CHOSE]->(o:Option)<-[:HAS_OPTION]-(q:Question)-[:TESTS]->(s:Skill) "
    "WHERE c.session = $session "
    "OPTIONAL MATCH (o)-[:REVEALS]->(m:Misconception)-[:HINDERS]->(h:Skill) "
    "OPTIONAL MATCH (m)-[:REPORTED_IN]->(src:Source) "
    "RETURN q.id AS qid, q.text AS qtext, o.label AS label, o.text AS otext, o.correct AS correct, "
    "s.id AS skill, m.id AS mid, m.description AS mdesc, h.id AS hinders, "
    "src.ref AS sref, src.status AS sstatus ORDER BY qid")
ROOTS_QUERY = (
    "MATCH (s:Skill) WHERE s.id IN $candidates "
    "AND NOT EXISTS { MATCH (s)-[:REQUIRES*1..]->(d:Skill) WHERE d.id IN $candidates } "
    "RETURN s.id AS id")
PATH_QUERY = (
    "MATCH p = shortestPath((a:Skill {id:$top})-[:REQUIRES*]->(b:Skill {id:$root})) "
    "RETURN [n IN nodes(p) | n.id] AS path")
QUERIES = {
    "answers": {"title": "1. Read the student's answers, the misconception each wrong option reveals and the skill it hinders",
                "cypher": ANSWERS_QUERY,
                "features": ["multi-hop pattern match", "OPTIONAL MATCH", "query parameters ($code, $session)"]},
    "roots": {"title": "2. Keep the skills with no other weak skill below them: the likely roots",
              "cypher": ROOTS_QUERY,
              "features": ["variable-length path (REQUIRES*1..)", "EXISTS subquery", "list parameter ($candidates)"]},
    "paths": {"title": "3. Draw the way from each weak skill down to its root",
              "cypher": PATH_QUERY,
              "features": ["shortestPath", "variable-length path (REQUIRES*)", "list comprehension over nodes(p)"]},
}


def status_of(right, wrong):
    """Rule 2: gap / ok / unsure / untested, from counts of right and wrong answers."""
    if right == 0 and wrong == 0:
        return "untested"
    if wrong >= 2 and wrong > right:
        return "gap"
    if (right > 0 and wrong == 0) or (right >= 2 and right > wrong):
        return "ok"
    return "unsure"


@dataclass
class Tally:
    right: int = 0
    wrong: int = 0

    @property
    def status(self):
        return status_of(self.right, self.wrong)


@dataclass
class Evidence:
    """One wrong answer, the misconception it shows, the skill it counts against, and the way down to the root."""
    question_id: str
    question_text: str
    chosen_label: str
    chosen_text: str
    misconception_id: str | None
    misconception: str | None
    skill_id: str
    path: list            # skill ids from `skill_id` down to the root
    source_ref: str = ""      # research reference for the misconception, if the pack gives one
    source_status: str = ""   # verified | unverified | ""


@dataclass
class Followup:
    question_id: str
    question_text: str
    skill_id: str
    reason: str


@dataclass
class Finding:
    root: str
    root_name: str
    result: str                       # "likely", "not_sure", or "weaker" (only with rank top/close)
    root_status: str                  # status of the root skill: gap or unsure
    prereqs: list                     # [{"id","name","status"}] direct prerequisites
    evidence: list = field(default_factory=list)
    followup: Followup | None = None
    check_by_hand: bool = False
    anchors: dict = field(default_factory=dict)    # skill id -> "CCSS Math 5.NF.1" (empty when unanchored)
    score: int = 0                    # distinct wrong options in the evidence


VERY_LOW = 0.4


@dataclass
class Diagnosis:
    student: str
    outcome: str                      # "no_answers" | "no_gap" | "findings"
    answered: int = 0
    score: int = 0
    statuses: dict = field(default_factory=dict)    # skill id -> Tally
    findings: list = field(default_factory=list)

    @property
    def very_low(self):
        """Below VERY_LOW of the answers right: guessing or a bad day is as likely as a gap, so check by hand."""
        return self.answered > 0 and self.score < VERY_LOW * self.answered

    @property
    def likely_roots(self):
        return [f.root for f in self.findings if f.result == LIKELY]


class Diagnoser:
    """Holds the skill map once, so many students can be diagnosed without re-reading it."""

    def __init__(self, db, session="default", rank="all"):
        if rank not in RANKS:
            raise ValueError(f"rank must be one of {RANKS}")
        self.db, self.session, self.rank = db, session, rank
        self.names = {r["id"]: r["name"] for r in rdb.run(db, "MATCH (s:Skill) RETURN s.id AS id, s.name_en AS name")}
        self.anchors = {sid: "" for sid in self.names}
        for r in rdb.run(db, "MATCH (s:Skill)-[:ANCHORED_IN]->(o:Outcome) RETURN s.id AS id, o.ref AS ref"):
            self.anchors[r["id"]] = r["ref"]
        self.prereqs = {sid: [] for sid in self.names}
        for r in rdb.run(db, "MATCH (a:Skill)-[:REQUIRES]->(b:Skill) RETURN a.id AS a, b.id AS b ORDER BY a, b"):
            self.prereqs[r["a"]].append(r["b"])
        self.questions = {sid: [] for sid in self.names}
        for r in rdb.run(db, "MATCH (q:Question)-[:TESTS]->(s:Skill) RETURN s.id AS s, q.id AS id, q.text AS text ORDER BY id"):
            self.questions[r["s"]].append((r["id"], r["text"]))

    def anchor(self, skill_id):
        """Curriculum anchor of a skill, e.g. "CCSS Math 5.NF.1", or "" when the pack gives none."""
        return self.anchors.get(skill_id, "")

    # -------------------------------------------------------------- reading the graph
    def students(self):
        return [r["code"] for r in rdb.run(
            self.db, "MATCH (st:Student)-[c:CHOSE]->() WHERE c.session = $session "
                     "RETURN DISTINCT st.code AS code ORDER BY code", {"session": self.session})]

    def _answers(self, code):
        return rdb.run(self.db, ANSWERS_QUERY, {"code": code, "session": self.session})

    def _roots(self, candidates):
        """Rule 4 (plan query): candidates with no other candidate below them."""
        return sorted(r["id"] for r in rdb.run(self.db, ROOTS_QUERY, {"candidates": list(candidates)}))

    def _path(self, top, root):
        """Skill ids from `top` down to `root`, or None when `top` does not depend on `root`."""
        if top == root:
            return [root]
        rows = rdb.run(self.db, PATH_QUERY, {"top": top, "root": root})
        return rows[0]["path"] if rows else None

    # -------------------------------------------------------------- the rules
    def diagnose(self, code):
        answers = self._answers(code)
        if not answers:
            return Diagnosis(code, "no_answers")

        tallies = {sid: Tally() for sid in self.names}
        wrongs = {sid: [] for sid in self.names}       # skill -> wrong answers counted against it
        answered_questions = {a["qid"] for a in answers}
        score = 0
        for a in answers:                              # rule 1
            if a["correct"]:
                tallies[a["skill"]].right += 1
                score += 1
                continue
            tallies[a["skill"]].wrong += 1
            wrongs[a["skill"]].append(a)
            if a["hinders"] and a["hinders"] != a["skill"]:
                tallies[a["hinders"]].wrong += 1
                wrongs[a["hinders"]].append(a)

        d = Diagnosis(code, "findings", answered=len(answers), score=score, statuses=tallies)
        candidates = [s for s, t in tallies.items() if t.status in ("gap", "unsure")]      # rule 3
        if not candidates:                                                                  # rule 8
            d.outcome = "no_gap"
            return d

        for root in self._roots(candidates):                                                # rule 4
            d.findings.append(self._finding(root, candidates, tallies, wrongs, answered_questions))
        self._rank(d.findings)
        return d

    def _rank(self, findings):
        """Optional: keep the likely root(s) with the most evidence, mark the other likely roots "weaker"."""
        likely = sorted((f for f in findings if f.result == LIKELY), key=lambda f: (-f.score, f.root))
        if self.rank == "all" or len(likely) < 2:
            return
        keep = likely[:1]
        if self.rank == "close" and likely[1].score >= CLOSE_RATIO * likely[0].score:
            keep = likely[:2]
        for f in likely:
            if f not in keep:
                f.result = WEAKER

    def _finding(self, root, candidates, tallies, wrongs, answered_questions):
        prereqs = [{"id": p, "name": self.names[p], "status": tallies[p].status} for p in self.prereqs[root]]
        root_status = tallies[root].status
        likely = root_status == "gap" and all(p["status"] == "ok" for p in prereqs)         # rule 5
        f = Finding(root, self.names[root], LIKELY if likely else NOT_SURE, root_status, prereqs)

        for c in candidates:                                                                # rule 7
            path = self._path(c, root)
            if path is None:
                continue
            for a in wrongs[c]:
                f.evidence.append(Evidence(a["qid"], a["qtext"], a["label"], a["otext"], a["mid"], a["mdesc"], c, path,
                                           a["sref"] or "", a["sstatus"] or ""))
        f.evidence.sort(key=lambda e: (len(e.path), e.question_id, e.skill_id))
        f.anchors = {sid: self.anchors[sid] for sid in {root, *(n for e in f.evidence for n in e.path)}}
        f.score = len({(e.question_id, e.chosen_label) for e in f.evidence})

        if not likely:                                                                      # rule 6
            f.followup = self._followup(root, prereqs, answered_questions)
            f.check_by_hand = f.followup is None
        return f

    def _followup(self, root, prereqs, answered):
        for p in prereqs:
            if p["status"] in ("untested", "unsure"):
                for qid, text in self.questions[p["id"]]:
                    if qid not in answered:
                        return Followup(qid, text, p["id"], f"{p['name']} comes first and has not been checked enough")
        for qid, text in self.questions[root]:
            if qid not in answered:
                return Followup(qid, text, root, "one more question on the likely root skill")
        return None
