"""RAG API: POST /ask with a question -> answer + sources.

Also used by n8n:
  POST /pipeline/run   re-runs the Part 1 pipeline (protected by the X-Token header)
  POST /v1/messages    relay to the Anthropic API that logs every n8n LLM call
"""

import csv
import json
import os
import secrets
import time
from pathlib import Path
from typing import Literal

import pandas as pd
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from pipeline.report import run_and_diff
from rag.llm import log_call, ask_llm
from rag.retrieve import Retriever

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
URLS = {row["doc_id"]: row["url"] for row in csv.DictReader(open(ROOT / "rag" / "sources.csv"))}
TABLE = ROOT / "data" / "processed" / "models.parquet"
ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"

SYSTEM = (
    "You answer questions about AI models using ONLY the numbered context passages. "
    "Cite the passages you use like [1], [2]. "
    "If the context does not contain the answer, say you don't know."
)

app = FastAPI(title="Model Scout RAG")
retriever = Retriever()  # loaded once, when the server starts


class Question(BaseModel):
    question: str
    method: Literal["dense", "bm25", "hybrid"] = "hybrid"
    k: int = Field(5, ge=1, le=10)  # more than 10 chunks only adds cost and noise


@app.post("/ask")
def ask(q: Question):
    chunks = retriever.search(q.method, q.question, q.k)
    context = "\n\n".join(f"[{i + 1}] (from {c['doc_id']})\n{c['text']}" for i, c in enumerate(chunks))
    answer = ask_llm(SYSTEM, f"Context:\n{context}\n\nQuestion: {q.question}")
    sources = [{"n": i + 1, "doc_id": c["doc_id"], "url": URLS.get(c["doc_id"])} for i, c in enumerate(chunks)]
    return {"answer": answer, "sources": sources}


@app.post("/pipeline/run")
def run_pipeline(x_token: str | None = Header(default=None)):
    """Re-runs the Part 1 pipeline and returns what changed (for the n8n weekly report).

    It calls the Artificial Analysis API (limited quota), so only callers that send
    the secret PIPELINE_TOKEN from .env in the X-Token header may run it.
    """
    expected = os.environ.get("PIPELINE_TOKEN")
    if not expected:
        raise HTTPException(503, "PIPELINE_TOKEN is not set in .env, so /pipeline/run is disabled.")
    if not x_token or not secrets.compare_digest(x_token, expected):
        raise HTTPException(401, "Missing or wrong X-Token header.")
    return run_and_diff()


# ---------- Relay for n8n, so its LLM calls are logged like ours ----------

def price_of(model: str) -> tuple[float, float] | None:
    """Input/output USD per 1M tokens for this model, from the Part 1 table (None if unknown)."""
    table = pd.read_parquet(TABLE)
    row = table[table["model_id"] == model]
    if row.empty:
        return None
    return row["price_input_per_1m"].iloc[0], row["price_output_per_1m"].iloc[0]


def log_n8n_call(model: str, input_tokens: int, output_tokens: int, latency: float) -> None:
    prices = price_of(model)
    cost = None if prices is None else (input_tokens * prices[0] + output_tokens * prices[1]) / 1_000_000
    log_call(model, input_tokens, output_tokens, cost, latency, source="n8n")


@app.post("/v1/messages")
async def anthropic_relay(request: Request):
    """Forwards a Claude call from n8n to Anthropic unchanged, and logs its tokens, cost and latency.

    In n8n, set the Anthropic credential's base URL to this API. n8n keeps sending its own
    API key; we only pass it on.
    """
    body = await request.json()
    headers = {k: v for k, v in request.headers.items()
               if k.lower() in ("x-api-key", "anthropic-version", "anthropic-beta", "content-type")}
    start = time.perf_counter()
    upstream = requests.post(ANTHROPIC_URL, headers=headers, json=body, stream=bool(body.get("stream")), timeout=600)

    if not body.get("stream"):
        data = upstream.json()
        if upstream.ok:
            usage = data.get("usage", {})
            log_n8n_call(data.get("model", body.get("model")), usage.get("input_tokens", 0),
                         usage.get("output_tokens", 0), time.perf_counter() - start)
        return JSONResponse(data, status_code=upstream.status_code)

    def stream():
        # Server-sent events: pass every line on, and read the token counts as they go by.
        model, input_tokens, output_tokens = body.get("model"), 0, 0
        for line in upstream.iter_lines():
            yield line + b"\n"
            if line.startswith(b"data:"):
                event = json.loads(line[5:])
                if event.get("type") == "message_start":
                    model = event["message"].get("model", model)
                    input_tokens = event["message"]["usage"].get("input_tokens", 0)
                elif event.get("type") == "message_delta":
                    output_tokens = event.get("usage", {}).get("output_tokens", output_tokens)
        if upstream.ok:
            log_n8n_call(model, input_tokens, output_tokens, time.perf_counter() - start)

    return StreamingResponse(stream(), status_code=upstream.status_code,
                             media_type=upstream.headers.get("content-type", "text/event-stream"))


@app.get("/v1/models")
def anthropic_models(request: Request):
    """n8n calls this to test the credential and list models: pass it on to Anthropic (nothing to log)."""
    headers = {k: v for k, v in request.headers.items()
               if k.lower() in ("x-api-key", "anthropic-version", "anthropic-beta")}
    upstream = requests.get("https://api.anthropic.com/v1/models", headers=headers,
                            params=dict(request.query_params), timeout=30)
    return JSONResponse(upstream.json(), status_code=upstream.status_code)
