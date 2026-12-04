"""Downloads each URL in sources.csv and saves its text to data/docs/<doc_id>.txt"""

import csv
from pathlib import Path

import requests
import trafilatura

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "data" / "docs"
SOURCES = ROOT / "rag" / "sources.csv"


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    for row in csv.DictReader(open(SOURCES)):
        if row["doc_id"] == "model-table":
            continue  # built from Part 1 by rag/table_doc.py
        out = DOCS / f"{row['doc_id']}.txt"
        if out.exists():
            print(f"{row['doc_id']}: already there, skipped")
            continue
        html = requests.get(row["url"], timeout=30, headers={"User-Agent": "model-scout-student"}).text
        text = trafilatura.extract(html) or ""
        out.write_text(text)
        warning = "  ⚠️ almost empty: add it by hand" if len(text) < 500 else ""
        print(f"{row['doc_id']}: {len(text)} characters{warning}")


if __name__ == "__main__":
    main()
