# Model Scout

An assistant that helps a team choose the right LLM. Elifiatek internship project.

Data: [Artificial Analysis](https://artificialanalysis.ai/) + official provider docs.

## Part 1: model table

### Run
    cp .env.example .env   # add your AA_API_KEY
    ./run_pipeline.sh

### How it works
1. `pipeline/fetch.py` downloads the AA data → `data/raw/aa_<date>.json` (never edited)
2. `data/raw/manual_models.csv`: what the API doesn't give (context, input types, open-weight), with source + date
3. `pipeline/build.py` joins and checks (`pipeline/schema.py`), then writes `data/processed/models.parquet`

### Choices
- Parquet: typed columns, small, easy to read with pandas for Parts 2–3
- Validation fails → nothing is written

Scenarios: [docs/part1-notes.md](docs/part1-notes.md)

## Part 2: RAG over model docs

### Run
    ./run_rag.sh                    # collect + table_doc + index + eval, in one command
    uvicorn rag.api:app --reload    # API -> http://127.0.0.1:8000/docs, POST /ask

Needs `ANTHROPIC_API_KEY` in `.env` for the API (the evaluation needs no key).

### How it works
1. `rag/sources.csv`: 25 sources (provider docs, pricing pages, Hugging Face model cards, Part 1 table)
2. `rag/collect.py` extracts the text of each page with trafilatura → `data/docs/*.txt`
3. `rag/table_doc.py` turns the Part 1 table into a document (`model-table.txt`)
4. `rag/index.py` cuts each document into 800-character chunks (150 overlap) and embeds them → 573 chunks
5. `rag/retrieve.py` finds the best chunks with 3 methods:
   - **dense**: cosine similarity between embeddings
   - **bm25**: keyword search
   - **hybrid** (default): both lists merged with Reciprocal Rank Fusion
6. `rag/api.py`: `POST /ask` gives the 5 best chunks to Claude Haiku 5.5, which answers using only them and cites [1], [2]…
7. `rag/llm.py` logs every call (model, tokens, cost, latency) to `logs/llm_calls.jsonl`
8. `rag/eval.py`: hit@3 on 20 questions (`rag/eval_questions.csv`) → `docs/part2-retrieval.md`

### Results (hit@3, 20 questions)
| method | hit@3 |
|---|---|
| dense | 55% |
| bm25 | 60% |
| hybrid | 70% |

### Choices
- Embeddings with `model2vec` (`minishlab/potion-base-8M`) and a numpy matrix instead of
  sentence-transformers + chromadb: PyTorch and onnxruntime have no build for an Intel Mac
  with Python 3.14. Same idea (vectors + cosine similarity), runs locally, free.
- Claude Haiku 5.5 for the answers: cheapest in the Part 1 table, enough to write from given passages.
- `data/index/` and `logs/` are not committed: the index is rebuilt with `python -m rag.index`.

Notes: [docs/part2-notes.md](docs/part2-notes.md) · Evaluation: [docs/part2-retrieval.md](docs/part2-retrieval.md)
