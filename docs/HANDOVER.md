# How to use this handover
1. Unzip. The `rootgap-handover` folder becomes your repo (rename it if you like). `.claude/` is hidden: check it was copied.
2. python -m venv .venv && source .venv/bin/activate && pip install relate-db==1.5.0 pytest
3. python scripts/verify_relate.py      (should end with "ALL OK")
4. Start `claude` in the folder and send:

       Read CLAUDE.md and docs/. Use the relate-python and relate skills.
       Build the 5 Dec milestone, writing tests first, then show me the fraction pack to review.

## Optional extra official skills
Relate also publishes task skills (not included here). From their install guide
https://relatedb.ai/docs/guides/agents/install-the-skill/ (not run or checked by me):

    npx skills add https://relatedb.ai --skill relate-schema-design
    npx skills add https://relatedb.ai --skill relate-query-tuning
    npx skills add https://relatedb.ai --skill relate-graphrag

This runs a third-party installer on your machine; read what it installs.
