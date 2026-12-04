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
