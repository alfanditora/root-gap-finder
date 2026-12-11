"""Eedi Misconceptions Graph v1.0 (CC BY 4.0) as a reference layer, kept in its own store.

We keep only fraction and decimal constructs, load them as
    (:EediMisconception {id, name})-[:SEEN_IN {pct}]->(:EediConstruct {id, name, subtopic, topic})
and use Relate full-text search to suggest Eedi misconceptions that look like ours. A suggestion is a lead only:
the pack author confirms each link (confirmed = yes) before it means anything.
"""
import csv
import os

from . import db as rdb
from .search import STOPWORDS
from .text import stem, stem_text, words

CREDIT = "Eedi Misconceptions Graph v1.0 by Eedi, CC BY 4.0, filtered by us"
LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"
REVISION = "fb9a4bedf17073a6e793822d7333b90f5a777ae6"
SOURCE = "https://huggingface.co/datasets/Eedi/Eedi-Misconceptions-Graph"
KEEP_TOPICS = ("Fractions", "Decimals", "Fractions, Decimals and Percentage Equivalence")
COLUMNS = ["MisconceptionId", "MisconceptionName", "ConstructId", "ConstructName", "SubTopicName", "TopicName",
           "PercentageMisconceptionExistsInThisConstruct"]
LINK_COLUMNS = ["misconception_id", "description", "rank", "eedi_id", "eedi_name", "confirmed"]
EXTRA_STOP = {"thinks", "believes", "instead", "when", "only", "same", "number", "numbers", "gives", "makes", "uses"}
SCHEMA = [
    "CREATE CONSTRAINT eedi_misconception IF NOT EXISTS FOR (n:EediMisconception) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT eedi_construct IF NOT EXISTS FOR (n:EediConstruct) REQUIRE n.id IS UNIQUE",
    "CREATE FULLTEXT INDEX eedi_text IF NOT EXISTS FOR (n:EediMisconception) ON EACH [n.search_text]",
]


class EediError(Exception):
    pass


def filter_rows(rows):
    """Fraction and decimal constructs only, in the columns we keep."""
    return [{c: r[c] for c in COLUMNS} for r in rows if r["TopicName"] in KEEP_TOPICS]


def read_eedi(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_eedi(db, rows):
    """Load the filtered rows into a store that holds no skill pack. Safe to run twice."""
    if rdb.run(db, "MATCH (s:Skill) RETURN count(s) AS n")[0]["n"]:
        raise EediError("This store holds a skill pack. Load the Eedi reference into a separate store, e.g. data/eedi.rl")
    for statement in SCHEMA:
        db.execute(statement)
    miscs = {r["MisconceptionId"]: r["MisconceptionName"] for r in rows}
    cons = {r["ConstructId"]: r for r in rows}
    with rdb.transaction(db):
        rdb.run(db, "UNWIND $rows AS r MERGE (m:EediMisconception {id:r.id}) SET m.name=r.name, m.search_text=r.st",
                {"rows": [{"id": int(k), "name": v, "st": stem_text(v)} for k, v in miscs.items()]})
        rdb.run(db, "UNWIND $rows AS r MERGE (c:EediConstruct {id:r.id}) SET c.name=r.name, c.subtopic=r.sub, c.topic=r.topic",
                {"rows": [{"id": int(k), "name": r["ConstructName"], "sub": r["SubTopicName"], "topic": r["TopicName"]}
                          for k, r in cons.items()]})
        rdb.run(db, "UNWIND $rows AS r MATCH (m:EediMisconception {id:r.m}), (c:EediConstruct {id:r.c}) "
                    "MERGE (m)-[s:SEEN_IN]->(c) SET s.pct=r.pct",
                {"rows": [{"m": int(r["MisconceptionId"]), "c": int(r["ConstructId"]),
                           "pct": float(r["PercentageMisconceptionExistsInThisConstruct"])} for r in rows]})


def _query_words(text):
    out, seen = [], set()
    for w in words(text):
        w = stem(w)
        if len(w) > 2 and w not in STOPWORDS and w not in EXTRA_STOP and w not in seen:
            seen.add(w)
            out.append(w)
    return out


def suggest_links(ref_db, pack, limit=3):
    """Up to `limit` Eedi misconceptions per pack misconception, best first. confirmed is left empty."""
    links = []
    for m in pack.misconceptions:
        q = " ".join(_query_words(m["description"]))
        if not q:
            continue
        rows = rdb.run(ref_db, "CALL db.index.fulltext.queryNodes('eedi_text', $q) YIELD node, score "
                               "RETURN node.id AS id, node.name AS name, score ORDER BY score DESC, id LIMIT $n",
                       {"q": q, "n": limit})
        for rank, r in enumerate(rows, start=1):
            links.append({"misconception_id": m["id"], "description": m["description"], "rank": rank,
                          "eedi_id": str(r["id"]), "eedi_name": r["name"], "confirmed": ""})
    return links


def write_links(links, path):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LINK_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(links)


def confirmed_links(path):
    """Only the links the pack author marked confirmed = yes."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("confirmed") or "").strip().lower() == "yes"]


def format_links(links, confirmed_only=False):
    lines = [f"Reference: {CREDIT} ({LICENCE_URL})"]
    if confirmed_only and not links:
        lines.append("No confirmed links yet. Set confirmed to yes for a link you checked by hand.")
    last = None
    for l in links:
        if l["misconception_id"] != last:
            lines.append(f"{l['misconception_id']}: {l['description']}")
            last = l["misconception_id"]
        lines.append(f"    {'confirmed' if confirmed_only else 'candidate ' + str(l['rank'])}: Eedi {l['eedi_id']} "
                     f"{l['eedi_name']}")
    return "\n".join(lines)
