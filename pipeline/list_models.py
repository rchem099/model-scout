"""Shows the models in the latest snapshot: provider, slug, name, intelligence."""

import json
import sys
from pathlib import Path

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"
snapshot = sorted(RAW_DIR.glob("aa_*.json"))[-1]
models = json.loads(snapshot.read_text())["data"]
query = sys.argv[1].lower() if len(sys.argv) > 1 else ""

def score_of(m):
    return (m.get("evaluations") or {}).get("artificial_analysis_intelligence_index")


# Best score first; models without a score (None) are hidden.
for m in sorted(models, key=lambda m: score_of(m) or -1, reverse=True):
    creator = m["model_creator"]["name"]
    score = score_of(m)
    if query in creator.lower() and score is not None:
        print(f"{creator:15} {m['slug']:40} {m['name']:35} IQ={score}")
