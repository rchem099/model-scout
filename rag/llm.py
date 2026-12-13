"""Calls Claude and logs every call to logs/llm_calls.jsonl."""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

load_dotenv()  # reads ANTHROPIC_API_KEY from .env

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "llm_calls.jsonl"
MODEL = "claude-haiku-5-5"  # small and cheap: enough to write an answer from given passages

# USD per 1M tokens: Claude Haiku 5.5 in our Part 1 table (data/processed/models.csv)
PRICE_IN = 0.1
PRICE_OUT = 0.5


def ask_llm(system, prompt, max_tokens=2000):
    if PRICE_IN is None or PRICE_OUT is None:
        raise SystemExit("Fill in PRICE_IN and PRICE_OUT in rag/llm.py from your models.csv")
    client = Anthropic()
    start = time.perf_counter()
    response = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    latency = time.perf_counter() - start
    usage = response.usage
    cost = (usage.input_tokens * PRICE_IN + usage.output_tokens * PRICE_OUT) / 1_000_000
    log_call(MODEL, usage.input_tokens, usage.output_tokens, cost, latency, source="rag-api")
    # Haiku 5.5 may send a "thinking" block first: keep only the text blocks
    return "".join(block.text for block in response.content if block.type == "text")


def log_call(model, input_tokens, output_tokens, cost, latency, source):
    """Append one LLM call to logs/llm_calls.jsonl. `source` says who made it (rag-api, n8n...)."""
    LOG.parent.mkdir(exist_ok=True)
    with open(LOG, "a") as f:
        f.write(json.dumps({
            "time": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "model": model,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": None if cost is None else round(cost, 6),
            "latency_s": round(latency, 3),
        }) + "\n")
