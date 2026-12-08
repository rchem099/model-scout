"""RAG API: POST /ask with a question -> answer + sources."""

import csv
from pathlib import Path
from typing import Literal

from pipeline.report import run_and_diff
from fastapi import FastAPI
from pydantic import BaseModel

from rag.llm import ask_llm
from rag.retrieve import Retriever

ROOT = Path(__file__).resolve().parent.parent
URLS = {row["doc_id"]: row["url"] for row in csv.DictReader(open(ROOT / "rag" / "sources.csv"))}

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
    k: int = 5


@app.post("/ask")
def ask(q: Question):
    chunks = retriever.search(q.method, q.question, q.k)
    context = "\n\n".join(f"[{i + 1}] (from {c['doc_id']})\n{c['text']}" for i, c in enumerate(chunks))
    answer = ask_llm(SYSTEM, f"Context:\n{context}\n\nQuestion: {q.question}")
    sources = [{"n": i + 1, "doc_id": c["doc_id"], "url": URLS.get(c["doc_id"])} for i, c in enumerate(chunks)]
    return {"answer": answer, "sources": sources}
@app.post("/pipeline/run")
def run_pipeline():
    """Re-runs the Part 1 pipeline and returns what changed (for the n8n weekly report)."""
    return run_and_diff()
