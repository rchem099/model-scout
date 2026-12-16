# Model Scout

> [!CAUTION]
> To try the project, copy `.env.example` to `.env` and add your own API keys.

An assistant that helps a team choose the right LLM, built as my internship project at Elifiatek.

The data comes from [Artificial Analysis](https://artificialanalysis.ai/) and each provider's official documentation.

## Part 1: model table

### Run
    cp .env.example .env   # add your AA_API_KEY
    ./run_pipeline.sh

### How it works
- `pipeline/fetch.py` downloads the Artificial Analysis data to `data/raw/aa_<date>.json`. That file is never edited.
- `data/raw/manual_models.csv` holds what the API doesn't provide (context window, input types, open weights), with a source and a date for each value.
- `pipeline/build.py` joins the two, checks them against the rules in `pipeline/schema.py`, and writes `data/processed/models.parquet`.

### Choices
- Parquet stores typed columns in small files, and pandas reads it directly in Parts 2 and 3.
- If validation fails, nothing is written.

The scenario choices are in [docs/part1-notes.md](docs/part1-notes.md).

## Part 2: RAG over model docs

### Run
    ./run_rag.sh                    # collect + table_doc + index + eval, in one command
    uvicorn rag.api:app --reload    # API -> http://127.0.0.1:8000/docs, POST /ask

The API needs `ANTHROPIC_API_KEY` in `.env`. The evaluation runs without a key.

### How it works
- `rag/sources.csv` lists 25 sources: provider docs, pricing pages, Hugging Face model cards and the Part 1 table.
- `rag/collect.py` extracts the text of each page with trafilatura and saves it to `data/docs/*.txt`.
- `rag/table_doc.py` turns the Part 1 table into a document (`model-table.txt`).
- `rag/index.py` splits each document into 800-character chunks with a 150-character overlap and embeds them, giving 573 chunks.
- `rag/retrieve.py` finds the best chunks with three methods:
   - **dense**: cosine similarity between embeddings
   - **bm25**: keyword search
   - **hybrid** (default): both result lists merged with Reciprocal Rank Fusion
- `rag/api.py` (`POST /ask`) passes the 5 best chunks to Claude Haiku 5.5, which answers from those chunks only and cites them as [1], [2] and so on.
- `rag/llm.py` logs every call (model, tokens, cost, latency) to `logs/llm_calls.jsonl`.
- `rag/eval.py` measures hit@3 on 20 questions (`rag/eval_questions.csv`) and writes the results to `docs/part2-retrieval.md`.

### Results (hit@3, 20 questions)
| method | hit@3 |
|---|---|
| dense | 55% |
| bm25 | 60% |
| hybrid | 70% |

### Choices
- Embeddings use `model2vec` (`minishlab/potion-base-8M`) and a numpy matrix instead of
  sentence-transformers and chromadb, because PyTorch and onnxruntime have no build for an Intel Mac
  with Python 3.14. The idea is the same (vectors and cosine similarity), and it runs locally for free.
- Claude Haiku 5.5 writes the answers. It's the cheapest model in the Part 1 table, and writing from passages it's given doesn't need more.
- `data/index/` and `logs/` aren't committed. Rebuild the index with `python -m rag.index`.

Notes: [docs/part2-notes.md](docs/part2-notes.md) · Evaluation: [docs/part2-retrieval.md](docs/part2-retrieval.md)

## Part 3: MCP server

A read-only MCP server over the Part 1 table (`mcp_server/server.py`), using the stdio transport.

| tool | what it does |
|---|---|
| list_models | lists models, with filters |
| compare_models | puts 2–5 models side by side and shows the best on each criterion |
| recommend_model | takes a use case and constraints, and returns ranked models with reasons |

### Use it in Claude Code
The server is declared in `.mcp.json`, so it's available whenever you run `claude` in this folder.
Check it with `claude mcp list`, or test it on its own with `mcp dev mcp_server/server.py`.

Run the tests (on a small fake table) with `python -m pytest tests -q`.

Notes:
- The server targets `mcp` 2.x, where `FastMCP` is called `MCPServer`.
- On an Intel Mac with Python 3.14, install it with `pip install --only-binary=cryptography "mcp[cli]"`,
  because the newest `cryptography` has no prebuilt version there.
- Every tool is marked read-only (`read_only_hint`).

More notes: [docs/part3-notes.md](docs/part3-notes.md)

## Part 4: Claude Code skills

The skills live in `.claude/skills/` and load automatically when you run `claude` in this folder.

- `model-advisor` (my own) guides Claude through choosing a model with the Part 3 MCP tools.
- `mcp-builder` comes from https://github.com/anthropics/skills/tree/main/skills/mcp-builder.

The trigger tests and my checklist are in [docs/part4-skills.md](docs/part4-skills.md).

## Part 5: n8n workflows

### Run

With Docker (Mac, Linux or Windows), one command starts n8n, the RAG API and the MCP server:

```bash
cp .env.example .env      # fill in AA_API_KEY, ANTHROPIC_API_KEY and PIPELINE_TOKEN
docker compose up
```

| service | from your browser | from inside n8n |
|---|---|---|
| n8n | http://localhost:5678 | |
| RAG API + `/pipeline/run` | http://localhost:8000/docs | `http://api:8000` |
| MCP server | http://localhost:8001/mcp | `http://mcp:8001/mcp` |

Without Docker, open three terminals instead:

```bash
n8n start                                                   # n8n on http://localhost:5678 (Node 22)
python -m mcp_server.server --http                          # MCP server over HTTP on :8001
uvicorn rag.api:app --port 8000                             # RAG API + /pipeline/run on :8000
```

This is the same MCP server as in Part 3, with two transports: stdio for Claude Code and Streamable HTTP for n8n. Without Docker, use `127.0.0.1` instead of `localhost` in n8n, because Node resolves `localhost` to IPv6 and the servers don't listen there.

### n8n settings
- In the weekly report, the HTTP Request node must send the `X-Token` header with the `PIPELINE_TOKEN` from `.env`. Otherwise `/pipeline/run` returns 401.
- To log n8n's Claude calls the same way as ours, set the Anthropic credential's base URL to the RAG API (`http://api:8000` with Docker, `http://127.0.0.1:8000` without). The API forwards each call to Anthropic and writes its model, tokens, cost and latency to `logs/llm_calls.jsonl`, with `"source": "n8n"`.

### What each node does

#### Workflow 1: chat agent

- **When chat message received** is the trigger. It starts the workflow every time a message is sent in the chat.
- **AI Agent** reads the question, decides which tools to call and writes the answer.
- **Anthropic Chat Model** is the LLM behind the agent (claude-haiku-5-5).
- **Simple Memory** keeps the last 10 messages, so the agent can handle follow-up questions.
- **Model-scout** is the MCP client. It connects to the Part 3 MCP server over HTTP to get prices, scores and recommendations.
- **search_model_docs** is an HTTP tool that calls the Part 2 RAG API to answer documentation questions, with sources.

![Chat agent workflow](docs/images/n8n-chat-workflow.png)

#### Workflow 2: weekly report

- **Schedule Trigger** starts the workflow every Monday at 9am.
- **HTTP Request** calls the API to re-run the Part 1 pipeline and gets the list of changes.
- **Code in JavaScript** turns that list into an email subject and body.
- **Send email** sends the report to my Gmail inbox over SMTP.

![Weekly report workflow](docs/images/n8n-weekly-workflow.png)

The test conversations and the email are in [docs/part5-notes.md](docs/part5-notes.md).

## What I learned

### Part 1

In this part, I had the opportunity to study AI models I had never used, and to learn more about AI models that are common to me. I did a comparison between 11 models, among which 5 are open-weight. The comparison was based on speed, IQ and role. I built a pipeline to keep the table updated and make sure it is correct.

### Part 2

In this part, I built a RAG for the first time. I started by choosing the sources and listing them in `sources.csv`, along with the table from Part 1. `collect.py` collects the content with trafilatura, then I implemented `index.py` and `retrieve.py` (hybrid search is the default). For the answer, `api.py` and `llm.py` pass the 5 best chunks to Haiku with the instruction "answer only from these passages".

While writing `eval.py`, I learned a new metric, hit@3: the percentage of questions for which the right source is among the top 3 results.

I also learned different search methods and tested them on 20 questions. Hybrid search finds the right source 70% of the time, compared with 55% for dense search alone, so it's the default.

### Part 3

In Part 3, I learned how to integrate and configure an MCP server. I gave Claude 3 tools: one that lists and filters models, one that compares them and shows which wins on each criterion, and one that recommends models based on the need.

I used the stdio transport because there's no authentication to manage, the data stays on my Mac, and I'm the only user. To open it to other people, I could switch to Streamable HTTP.

I learned how to test an MCP server. I wrote `test_mcp_tools.py` with 5 automated tests. I also tested it in a conversation directly in Claude Code, with the prompt "Compare les deux modèles Anthropic du tableau." ("Compare the two Anthropic models in the table.").

### Part 4

In this part, I practiced importing skills. I imported `mcp-builder` from Anthropic's skills library to improve what I built in Part 3. It's a guide for building good MCP servers in Python or TypeScript, and Claude Code loads it when you ask it to create or improve an MCP server.

Then I created the `model-advisor` skill, which uses our MCP server to guide the choice of a model.
Two prompts that triggered it: the questions from scenarios A and B covered in Part 1.
One prompt that did not trigger it: "Combien de tokens représente à peu près une page de texte en anglais ?" ("Roughly how many tokens is one page of English text?").

10 points I find important when creating a skill:

1. A precise description. It should say when to use the skill, in the words a user would actually use.
2. Also say when NOT to use it.
3. One goal per skill.
4. Clear, ordered steps. For example, in this project: call `recommend_model`, compare with `compare_models`, then justify the choice.
5. Name the exact tools to call.
6. A short SKILL.md.
7. Don't make up data. The skill should tell Claude to rely on the MCP server's numbers and cite the source, not its memory.
8. Test the triggering. You need prompts that should trigger it and at least one that shouldn't, like the test above. If the result is wrong, fix the description.
9. Give an example of the expected output. Show in the skill what the final answer should look like, for example a small table with 2 or 3 models, the estimated cost and one sentence of justification.
10. Plan for missing information. If the user gives no budget or volume, the skill should tell Claude to ask.

### Part 5

In this part I implemented 2 n8n workflows. The first one is an AI agent triggered by a question sent by the user. It uses the MCP server and the RAG we implemented in part 2 and part 3.

I tested the first workflow with three questions:

* "Quels modèles acceptent les PDF ?" ("Which models accept PDFs?")
* "Compare les deux moins chers." ("Compare the two cheapest.")
* "Selon la documentation, comment Claude gère-t-il les images ?" ("According to the documentation, how does Claude handle images?")

The first one called the MCP, the second one called the memory and the MCP, and the third one called the RAG, so the test was successful.

While working on workflow 2, I've learned to implement a workflow that's automatically triggered every Monday at 9am. This workflow makes a weekly report by launching the pipeline we made in part 1, which takes data from Artificial Analysis and updates the table, and finally sends me an email about the changes that were made.
