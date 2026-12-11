# Eedi Misconceptions Graph (reference layer)

**Eedi Misconceptions Graph v1.0 by Eedi, CC BY 4.0, filtered by us.**

- Source: https://huggingface.co/datasets/Eedi/Eedi-Misconceptions-Graph, revision
  `fb9a4bedf17073a6e793822d7333b90f5a777ae6`, file `data/misconception-map.csv`. Copyright (c) 2026 Eedi Ltd.
- Licence: Creative Commons Attribution 4.0 International, https://creativecommons.org/licenses/by/4.0/
  (checked on 10 Dec 2026 on Eedi's own page, https://www.eedi.com/news/eedis-misconception-graph-is-now-a-public-good,
  and in the dataset's LICENSE file).
- **Changes we made:** kept only rows whose TopicName is "Fractions", "Decimals" or "Fractions, Decimals and Percentage
  Equivalence" (2,048 of 19,294 rows; 1,066 misconceptions), kept 7 of the 11 columns, and sorted the rows.
  `python scripts/fetch_eedi.py` repeats this. We did not change any names or numbers.
- This is a reference only. It is loaded into its own store (`rootgap eedi load ... --db data/eedi.rl`), never mixed
  with the skill packs. Eedi's graph has no prerequisite links between skills. Eedi does not endorse this project.
- Do not confuse it with Eedi's Kaggle competition data, which has a non-commercial licence and is not used here.
