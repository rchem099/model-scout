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

## Part 2: RAG over model docs (in progress)

### Run
    python -m rag.collect      # downloads the pages in rag/sources.csv -> data/docs/*.txt
    python -m rag.table_doc    # turns the Part 1 table into data/docs/model-table.txt
    python -m rag.index        # chunks + embeddings -> data/index/

### How it works
1. `rag/sources.csv`: 25 sources (provider docs, pricing pages, Hugging Face model cards, Part 1 table)
2. `rag/collect.py` extracts the text of each page with trafilatura (skips pages already downloaded)
3. `rag/index.py` cuts each document into 800-character chunks (150 overlap) and embeds them → 573 chunks
4. `rag/retrieve.py` finds the best chunks for a question with 3 methods:
   - **dense**: cosine similarity between embeddings
   - **bm25**: keyword search
   - **hybrid**: both lists merged with Reciprocal Rank Fusion

### Choices
- Embeddings with `model2vec` (`minishlab/potion-base-8M`) and a numpy matrix instead of
  sentence-transformers + chromadb: PyTorch and onnxruntime have no build for an Intel Mac
  with Python 3.14. Same idea (vectors + cosine similarity), runs locally, free.
- `data/index/` is not committed: it is rebuilt with `python -m rag.index`.

### Next
- 20 test questions and the dense / BM25 / hybrid comparison
