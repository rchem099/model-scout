"""Raw JSON + CSV -> checked -> data/processed/models.parquet"""

import json
import sys
from pathlib import Path

import pandas as pd
from pydantic import ValidationError

from pipeline.schema import ModelRow, check_table

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"


def extract(m):
    """Takes only the fields we need from one AA model."""
    perf = m.get("performance_v3") or {}  # the old "performance" returns null from 2026-12-10
    price = m.get("pricing") or {}
    ev = m.get("evaluations") or {}
    return {
        "intelligence_index": ev.get("artificial_analysis_intelligence_index"),
        "output_tokens_per_second": perf.get("mean_output_tokens_per_second"),
        "time_to_first_token_s": perf.get("mean_time_to_first_token_seconds"),
        "price_input_per_1m": price.get("price_1m_input_tokens"),
        "price_output_per_1m": price.get("price_1m_output_tokens"),
        "aa_source": f"https://artificialanalysis.ai/models/{m['slug']}",
    }


def main():
    snapshot_file = sorted(RAW_DIR.glob("aa_*.json"))[-1]  # the most recent
    snapshot = json.loads(snapshot_file.read_text())
    aa = {m["slug"]: m for m in snapshot["data"]}
    manual = pd.read_csv(RAW_DIR / "manual_models.csv")

    rows, problems = [], []
    for rec in manual.to_dict(orient="records"):
        if rec["aa_slug"] not in aa:
            problems.append(f"{rec['model_id']}: slug '{rec['aa_slug']}' not found in AA")
            continue
        data = {**rec, **extract(aa[rec["aa_slug"]]), "aa_fetched_at": snapshot["fetched_at"]}
        data = {k: (None if pd.isna(v) else v) for k, v in data.items()}  # empty cell -> None
        try:
            rows.append(ModelRow(**data))
        except ValidationError as e:
            for err in e.errors():
                problems.append(f"{rec['model_id']}: {err['loc'][0]}: {err['msg']}")

    if not problems:
        problems = check_table(rows)
    if problems:
        print("❌ Validation failed, nothing saved:")
        for p in problems:
            print("  -", p)
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    table = pd.DataFrame([r.model_dump(mode="json") for r in rows])
    # Scenario A: 1M tickets/month, ~500 input + 200 output tokens each.
    # Prices are per 1M tokens, so 1M tickets x 500 tokens = 500 x the input price.
    table["monthly_cost_scenario_a_usd"] = (
        500 * table["price_input_per_1m"] + 200 * table["price_output_per_1m"]
    ).round(2)
    table.to_parquet(OUT_DIR / "models.parquet", index=False)
    table.to_csv(OUT_DIR / "models.csv", index=False)
    print(f"✅ {len(table)} models, {table['provider'].nunique()} providers -> data/processed/models.parquet")


if __name__ == "__main__":
    main()
