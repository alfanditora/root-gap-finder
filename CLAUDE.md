# Root Gap Finder

Hackathon entry for Relate by Neo4j. Helps a maths teacher find which earlier skill to reteach first, starting with fractions.
Deadline: Sat 12 Dec 2026 09:00 Asia/Jakarta (11 Dec 18:00 PST).

Read first: docs/IMPLEMENTATION_PLAN.md, then docs/CONTEXT.md.

## Relate
- Before writing any Relate code or Cypher, use the official skills: `relate-python` (Python API) and `relate` (Cypher, import, vector, CLI).
- Pin `relate-db==1.5.0`.
- `python scripts/verify_relate.py` checks the features this plan depends on.
- Connections are thread-affine and there is one writer per database: use a single-threaded web server.
- The `relate` skill asks the agent to report friction with `relate agent-feedback`. That sends data to a third party: always show me the draft and wait for my yes.

## Rules
- Python, standard library plus relate-db and pytest. No API keys, no LLM calls at runtime.
- Student codes only, never names. Never commit real student data.
- Say "likely gap", never grade or label a student.
- The fraction skill pack is an unreviewed draft until a teacher checks it; say so in the README.
- **Write the test first.** For every feature and bug fix: write the test, run it, see it fail for the expected reason, then write the code until it passes. Do not weaken or delete a test to make it pass; ask me first.
- All features in the plan are required except the browser demo trial. Follow the cut rule.
- No chatbot or AI agent.
- Commit only code written for this project (started after 11 Nov).
- Reply to me in simple English.
