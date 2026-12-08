"""Re-runs the Part 1 pipeline and returns what changed. Used by the n8n weekly report."""

import pandas as pd

from pipeline import build, fetch
from pipeline.build import OUT_DIR

TRACKED = [
    "intelligence_index", "price_input_per_1m", "price_output_per_1m",
    "output_tokens_per_second", "time_to_first_token_s", "context_window",
]


def plain(value):
    # numpy numbers -> plain Python numbers, so they can be sent as JSON
    return value.item() if hasattr(value, "item") else value


def diff(old: pd.DataFrame, new: pd.DataFrame) -> list[dict]:
    old_i, new_i = old.set_index("model_id"), new.set_index("model_id")
    changes = [{"model_id": m, "change": "added"} for m in new_i.index.difference(old_i.index)]
    changes += [{"model_id": m, "change": "removed"} for m in old_i.index.difference(new_i.index)]
    for m in new_i.index.intersection(old_i.index):
        for col in TRACKED:
            before, after = old_i.at[m, col], new_i.at[m, col]
            if before != after:
                changes.append({"model_id": m, "field": col, "before": plain(before), "after": plain(after)})
    return changes


def run_and_diff() -> dict:
    table = OUT_DIR / "models.parquet"
    old = pd.read_parquet(table) if table.exists() else None
    fetch.main()
    try:
        build.main()
    except SystemExit as e:
        if e.code:  # build refused the new data: the old table is untouched
            return {"ok": False, "error": "Validation failed. Run ./run_pipeline.sh to see why."}
    new = pd.read_parquet(table)
    return {"ok": True, "models": len(new), "changes": diff(old, new) if old is not None else []}