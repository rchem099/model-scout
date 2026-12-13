"""Model Scout MCP server: read-only tools over the Part 1 model table."""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Literal

import pandas as pd
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

ROOT = Path(__file__).resolve().parent.parent
# Tests can point to another table with MODEL_SCOUT_TABLE.
TABLE = Path(os.environ.get("MODEL_SCOUT_TABLE", ROOT / "data" / "processed" / "models.parquet"))

# stdio transport: stdout carries the MCP messages, so logs must go to stderr. Never print().
logging.basicConfig(stream=sys.stderr, level=logging.INFO)
log = logging.getLogger("model-scout")

mcp = MCPServer("model-scout")

# Tells clients that no tool changes anything (the brief requires a read-only server).
READ_ONLY = ToolAnnotations(read_only_hint=True)

InputType = Literal["text", "image", "audio", "video", "pdf"]
COLUMNS = [
    "model_id", "name", "provider", "intelligence_index", "price_input_per_1m",
    "price_output_per_1m", "output_tokens_per_second", "time_to_first_token_s",
    "context_window", "input_types", "open_weights", "aa_fetched_at",
]


def load_table() -> pd.DataFrame:
    """Read the table on every call, so a pipeline re-run is seen without restarting."""
    df = pd.read_parquet(TABLE)
    df["input_types"] = df["input_types"].apply(list)
    return df


def to_records(df: pd.DataFrame) -> list[dict]:
    # to_json -> json.loads turns numpy types into plain Python types.
    return json.loads(df[COLUMNS].to_json(orient="records"))


@mcp.tool(annotations=READ_ONLY)
def list_models(
    provider: str | None = None,
    open_weights_only: bool = False,
    input_type: InputType | None = None,
    max_input_price: float | None = None,
) -> list[dict]:
    """List the LLMs in the Model Scout table, with their benchmark score, prices, speed,
    context window and input types. Use this to see which models exist or to filter them.

    Args:
        provider: keep only this provider, e.g. "Anthropic", "OpenAI", "Google", "Mistral".
        open_weights_only: keep only models whose weights can be downloaded and self-hosted.
        input_type: keep only models that accept this input, e.g. "image" or "pdf".
        max_input_price: keep only models costing at most this many USD per 1M input tokens.

    Prices are USD per 1 million tokens. intelligence_index is the Artificial Analysis score (0-100).
    """
    df = load_table()
    if provider:
        df = df[df["provider"].str.lower() == provider.lower()]
    if open_weights_only:
        df = df[df["open_weights"]]
    if input_type:
        df = df[df["input_types"].apply(lambda types: input_type in types)]
    if max_input_price is not None:
        df = df[df["price_input_per_1m"] <= max_input_price]
    log.info("list_models -> %d models", len(df))
    return to_records(df.sort_values("intelligence_index", ascending=False))


@mcp.tool(annotations=READ_ONLY)
def compare_models(model_ids: list[str]) -> dict:
    """Compare 2 to 5 LLMs side by side and say which one is best on each criterion
    (smartest, cheapest, fastest, lowest latency, biggest context).
    Use this when the user names specific models and wants to know how they differ.

    Args:
        model_ids: 2 to 5 model ids as returned by list_models (the "model_id" field).
    """
    if not 2 <= len(model_ids) <= 5:
        return {"error": "Give between 2 and 5 model_ids."}
    df = load_table()
    unknown = [m for m in model_ids if m not in set(df["model_id"])]
    if unknown:
        return {"error": f"Unknown model_id: {unknown}", "valid_ids": sorted(df["model_id"])}

    chosen = df[df["model_id"].isin(model_ids)]
    best_by = {
        "smartest": chosen.loc[chosen["intelligence_index"].idxmax(), "model_id"],
        "cheapest_input": chosen.loc[chosen["price_input_per_1m"].idxmin(), "model_id"],
        "cheapest_output": chosen.loc[chosen["price_output_per_1m"].idxmin(), "model_id"],
        "fastest_output": chosen.loc[chosen["output_tokens_per_second"].idxmax(), "model_id"],
        "lowest_latency": chosen.loc[chosen["time_to_first_token_s"].idxmin(), "model_id"],
        "biggest_context": chosen.loc[chosen["context_window"].idxmax(), "model_id"],
    }
    return {"models": to_records(chosen), "best_by": best_by}


UseCase = Literal["high_volume_cheap", "complex_reasoning", "low_latency_chat"]

# How much each criterion counts for each use case (each row adds up to 1).
# speed = output tokens per second (how fast it writes once started)
# latency = time to first token (how long the user waits before anything appears)
WEIGHTS = {
    "high_volume_cheap": {"intelligence": 0.2, "price": 0.6, "speed": 0.15, "latency": 0.05},
    "complex_reasoning": {"intelligence": 0.7, "price": 0.15, "speed": 0.1, "latency": 0.05},
    "low_latency_chat": {"intelligence": 0.2, "price": 0.1, "speed": 0.2, "latency": 0.5},
}


def scale(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
    """Put values between 0 (worst) and 1 (best) among the candidates."""
    low, high = values.min(), values.max()
    if high == low:
        return pd.Series(1.0, index=values.index)
    scaled = (values - low) / (high - low)
    return scaled if higher_is_better else 1 - scaled


@mcp.tool(annotations=READ_ONLY)
def recommend_model(
    use_case: UseCase,
    max_input_price: float | None = None,
    needs_input_types: list[InputType] | None = None,
    min_context_window: int = 0,
    must_be_open_weights: bool = False,
    top_n: int = 3,
) -> dict:
    """Recommend the best LLMs for a project, ranked, with the reasons for each.
    Use this when the user describes what they want to build and asks which model to choose.

    Args:
        use_case: the kind of workload.
            "high_volume_cheap" = many simple requests where cost matters most (classification, tagging).
            "complex_reasoning" = hard tasks where quality matters most (long contracts, analysis, code).
            "low_latency_chat" = interactive chat where fast answers matter most.
        max_input_price: budget, max USD per 1M input tokens.
        needs_input_types: inputs the model must accept, e.g. ["pdf"] or ["image"].
        min_context_window: minimum context in tokens (a 200-page document is roughly 100,000+ tokens).
        must_be_open_weights: true if data must stay on the client's own servers (self-hosting).
        top_n: how many models to return.
    """
    df = load_table()
    removed = []
    if max_input_price is not None:
        removed.append(f"{(df['price_input_per_1m'] > max_input_price).sum()} over budget")
        df = df[df["price_input_per_1m"] <= max_input_price]
    for needed in needs_input_types or []:
        missing = ~df["input_types"].apply(lambda types: needed in types)
        removed.append(f"{missing.sum()} without {needed} input")
        df = df[~missing]
    if min_context_window:
        removed.append(f"{(df['context_window'] < min_context_window).sum()} with too small a context")
        df = df[df["context_window"] >= min_context_window]
    if must_be_open_weights:
        removed.append(f"{(~df['open_weights']).sum()} not open-weight")
        df = df[df["open_weights"]]

    if df.empty:
        return {"recommendations": [], "message": "No model matches all constraints.", "removed": removed}

    # Blended price: assume 3 input tokens for 1 output token (a common rule of thumb).
    blended = (3 * df["price_input_per_1m"] + df["price_output_per_1m"]) / 4
    w = WEIGHTS[use_case]
    df = df.assign(
        score=w["intelligence"] * scale(df["intelligence_index"])
        + w["price"] * scale(blended, higher_is_better=False)
        + w["speed"] * scale(df["output_tokens_per_second"])
        + w["latency"] * scale(df["time_to_first_token_s"], higher_is_better=False),
        blended_price=blended,
    ).sort_values("score", ascending=False)

    recommendations = []
    for rank, row in enumerate(df.head(top_n).itertuples(), start=1):
        recommendations.append({
            "rank": rank,
            "model_id": row.model_id,
            "name": row.name,
            "provider": row.provider,
            "score": round(row.score, 3),
            "reasons": [
                f"intelligence index {row.intelligence_index}",
                f"${row.price_input_per_1m} in / ${row.price_output_per_1m} out per 1M tokens "
                f"(blended ${row.blended_price:.2f})",
                f"{row.output_tokens_per_second:.0f} tokens/s, first token after {row.time_to_first_token_s:.2f}s",
                f"context {row.context_window:,} tokens, inputs: {', '.join(row.input_types)}",
                "open weights (can be self-hosted)" if row.open_weights else "API only",
            ],
        })
    return {
        "use_case": use_case,
        "weights": w,
        "filtered_out": removed,
        "candidates_left": len(df),
        "recommendations": recommendations,
        "data_date": str(df["aa_fetched_at"].max()),
    }


if __name__ == "__main__":
    if "--http" in sys.argv:
        # Streamable HTTP, for n8n: http://127.0.0.1:8001/mcp
        # In Docker, MCP_HOST=0.0.0.0 so the n8n container can reach it as http://mcp:8001/mcp.
        host = os.environ.get("MCP_HOST", "127.0.0.1")
        security = None
        if host != "127.0.0.1":
            # Only accept requests addressed to these host names (protection against DNS rebinding).
            security = TransportSecuritySettings(
                allowed_hosts=["mcp:*", "127.0.0.1:*", "localhost:*"],
                allowed_origins=["http://mcp:*", "http://127.0.0.1:*", "http://localhost:*"],
            )
        mcp.run(transport="streamable-http", host=host, port=8001, transport_security=security)
    else:
        mcp.run()  # stdio, for Claude Code