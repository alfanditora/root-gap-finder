"""Open a Relate store, set up the schema, run Cypher."""
from contextlib import contextmanager

import relate

SCHEMA = [
    "CREATE CONSTRAINT skill_id IF NOT EXISTS FOR (n:Skill) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT question_id IF NOT EXISTS FOR (n:Question) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT option_id IF NOT EXISTS FOR (n:Option) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT misconception_id IF NOT EXISTS FOR (n:Misconception) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT outcome_ref IF NOT EXISTS FOR (n:Outcome) REQUIRE n.ref IS UNIQUE",
    "CREATE CONSTRAINT source_ref IF NOT EXISTS FOR (n:Source) REQUIRE n.ref IS UNIQUE",
    "CREATE CONSTRAINT class_name IF NOT EXISTS FOR (n:Class) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT student_code IF NOT EXISTS FOR (n:Student) REQUIRE n.code IS UNIQUE",
    "CREATE FULLTEXT INDEX skill_text IF NOT EXISTS FOR (n:Skill) ON EACH [n.search_text]",
    "CREATE FULLTEXT INDEX question_text IF NOT EXISTS FOR (n:Question) ON EACH [n.search_text]",
]


def open_db(path=":memory:", read_only=False):
    """Open (and for a writable store, prepare) a Relate store. One thread only."""
    db = relate.connect(path, read_only=True) if read_only else relate.connect(path)
    if not read_only:
        for statement in SCHEMA:
            db.execute(statement)
    return db


def run(db, cypher, params=None):
    """Run one statement and return the rows as plain dicts."""
    return [dict(r) for r in db.execute(cypher, params or {})]


@contextmanager
def transaction(db):
    """All writes inside the block commit together, or none do."""
    db.autocommit = False
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally:
        db.autocommit = True
