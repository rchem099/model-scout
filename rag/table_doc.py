"""Turns models.csv (Part 1) into a text document the RAG can search."""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
df = pd.read_csv(ROOT / "data" / "processed" / "models.csv")
lines = [
    f"{r.name} ({r.provider}): input price ${r.price_input_per_1m} per 1M tokens, "
    f"output price ${r.price_output_per_1m} per 1M tokens, inputs: {r.input_types}, "
    f"context window {r.context_window} tokens, open weights: {r.open_weights}, "
    f"intelligence index {r.intelligence_index}."
    for r in df.itertuples()
]
(ROOT / "data" / "docs" / "model-table.txt").write_text("\n".join(lines))
print(f"{len(lines)} models written to data/docs/model-table.txt")
