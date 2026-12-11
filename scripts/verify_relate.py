"""Check the Relate features the plan depends on, on a tiny graph."""
import os, tempfile
import relate

path = os.path.join(tempfile.mkdtemp(), "check.rl")
db = relate.connect(path)
def run(q, **p):
    return [dict(r) for r in db.execute(q, p)]

run("CREATE CONSTRAINT skill_id IF NOT EXISTS FOR (s:Skill) REQUIRE s.id IS UNIQUE")
run("UNWIND $rows AS r MERGE (s:Skill {id:r.id}) SET s.name=r.name",
    rows=[{"id": i, "name": n} for i, n in [("a", "parts"), ("b", "equivalent"), ("c", "adding")]])
run("UNWIND $rows AS r MATCH (x:Skill {id:r[0]}),(y:Skill {id:r[1]}) MERGE (x)-[:REQUIRES]->(y)",
    rows=[["c", "b"], ["b", "a"]])

roots = run("""MATCH (s:Skill) WHERE s.id IN $c
  AND NOT EXISTS { MATCH (s)-[:REQUIRES*1..]->(d:Skill) WHERE d.id IN $c }
  RETURN s.id AS id""", c=["b", "c"])
assert roots == [{"id": "b"}], roots

p = run("""MATCH p = shortestPath((x:Skill {id:$top})-[:REQUIRES*]->(y:Skill {id:$root}))
  RETURN [n IN nodes(p) | n.id] AS path""", top="c", root="a")
assert p == [{"path": ["c", "b", "a"]}], p

assert run("MATCH (s:Skill) WHERE EXISTS { MATCH (s)-[:REQUIRES*1..]->(s) } RETURN s.id") == []

run("CREATE FULLTEXT INDEX skill_text IF NOT EXISTS FOR (s:Skill) ON EACH [s.name]")
hit = run("CALL db.index.fulltext.queryNodes('skill_text','adding') YIELD node, score RETURN node.id AS id")
assert hit and hit[0]["id"] == "c", hit

db.close()
db = relate.connect(path, read_only=True)
assert run("MATCH (s:Skill) RETURN count(s) AS n") == [{"n": 3}]
db.close()
print("ALL OK")
