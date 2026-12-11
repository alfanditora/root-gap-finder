"""Download Eedi Misconceptions Graph v1.0 (CC BY 4.0) at a fixed revision and keep fraction and decimal constructs.

    python scripts/fetch_eedi.py

Writes reference/eedi/eedi_fractions_decimals.csv. Licence checked on Eedi's own page
(https://www.eedi.com/news/eedis-misconception-graph-is-now-a-public-good) and in the dataset's LICENSE file.
"""
import csv
import io
import os
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from rootgap.eedi import COLUMNS, REVISION, SOURCE, filter_rows  # noqa: E402

URL = f"{SOURCE}/resolve/{REVISION}/data/misconception-map.csv"
OUT = os.path.join(ROOT, "reference", "eedi", "eedi_fractions_decimals.csv")

if __name__ == "__main__":
    with urllib.request.urlopen(URL, timeout=120) as r:
        text = r.read().decode("utf-8-sig")
    rows = filter_rows(list(csv.DictReader(io.StringIO(text))))
    rows.sort(key=lambda r: (int(r["MisconceptionId"]), int(r["ConstructId"])))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"Kept {len(rows)} rows ({len({r['MisconceptionId'] for r in rows})} misconceptions) in {OUT}")
