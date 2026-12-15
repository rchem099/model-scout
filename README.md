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
- `mcp-builder` comes from https://github.com/anthropics/skills/tree/main/skills/mcp-builder. I checked it before installing it (see the docs).

The trigger tests, the safety check and my checklist are in [docs/part4-skills.md](docs/part4-skills.md).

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

Dans cette partie, j'ai eu ma première expérience de construction d'un RAG. J'ai commencé par choisir les sources et je les ai mises dans le fichier `sources.csv`, ainsi que le tableau qu'on a fait dans la partie 1. `collect.py` collecte les informations avec trafilatura, puis j'ai implémenté `index.py` et `retrieve.py` (l'hybride est le choix par défaut). Pour la réponse, `api.py` et `llm.py` donnent les 5 meilleurs chunks à Haiku avec la consigne « réponds uniquement à partir de ces passages ».

En faisant `eval.py`, j'ai abordé une nouvelle notion, le hit@3 : c'est le pourcentage de questions pour lesquelles la bonne source se trouve parmi les 3 premiers résultats.

J'ai aussi appris différents types de recherche, testés sur 20 questions. L'hybride trouve la bonne source dans 70 % des cas, contre 55 % pour le dense seul, donc c'est celle qu'on utilise par défaut.

### Part 3

En faisant la partie 3, j'ai appris à intégrer et configurer un serveur MCP. Ici, j'ai donné à Claude 3 outils : un qui liste les modèles et les filtre, un qui les compare et dit lequel gagne sur chaque critère, et un autre qui recommande des modèles en fonction du besoin.

J ai utilise la methode stdio car il n y a pas d authentification a gerer et les donnees restent sur mon mac + je suis le seul utilisateur, pour passer l'utilisation à d'autres personnes je pourrais configurer le switch vers Streamable http

J'ai appris comment tester un serveur MCP. Ici, j'ai implémenté `test_mcp_tools.py` pour 5 tests automatiques. J'ai aussi testé en faisant une conversation directement dans Claude Code, en posant la question « Compare les deux modèles Anthropic du tableau. »

### Part 4

Dans cette partie, j'ai pratiqué l'importation des skills, j ai importé un mcp-builder depuis la librairie des skills de claude afin d'ameliorer ce que j ai realise dans la partie 3 (C'est un guide pour construire de bons serveurs MCP, en Python ou en TypeScript. Quand tu demandes à Claude Code de créer ou d'améliorer un serveur MCP, il charge ce skill).
Ensuite j'ai cree le skill Model-advisor qui utilise notre serveur MCP afin de guider le choix du model.
Voici 2 prompts qui l'ont declenché: Les questions des scenarios A et B qu'on traité dans la partie 1
Voici 1prompt ou ca a n a pas declenche le skill: Combien de tokens représente à peu près une page de texte en anglais ?

10 points que je trouve important en creeant un skill:

1. Une description précise. CElle doit dire quand l'utiliser, avec les mots que l'utilisateur emploierait .
2. Dire aussi quand NE PAS l'utiliser. 
3. Un seul objectif par skill. 
4. Des étapes claires et ordonnées. Par exemple dans le cas de notre projet appeler `recommend_model`, comparer avec `compare_models`, puis justifier le choix. 
5. Nommer exactement les outils à appeler. 
6. Un SKILL.md court. 
7. Ne pas inventer de données. Le skill doit dire à Claude de s'appuyer sur les chiffres du serveur MCP et de citer la source, pas sur sa mémoire.
8. Tester le déclenchement. Il faut des prompts qui doivent le déclencher, et au moins un qui ne doit pas comme le test qu'on a fait precedemment. Si le résultat est faux, on corrige la description.
9. Donner un exemple de résultat attendu. Il faut montrer dans le skill à quoi doit ressembler la réponse finale, par exemple un petit tableau avec 2 ou 3 modèles, le coût estimé et une phrase de justification.
10. Prévoir les cas où il manque des informations. Si l'utilisateur ne donne ni budget ni volume, le skill doit dire à Claude de poser la question

### Part 5

In this part I implemented 2 n8n workflows. The first one is an AI agent triggered by a question sent by the user. It uses the MCP server and the RAG we implemented in part 2 and part 3.

I tested the first workflow with three questions:

* « Quels modèles acceptent les PDF ? »
* « Compare les deux moins chers. »
* « Selon la documentation, comment Claude gère-t-il les images ? »

The first one called the MCP, the second one called the memory and the MCP, and the third one called the RAG, so the test was successful.

While working on workflow 2, I've learned to implement a workflow that's automatically triggered every Monday at 9am. This workflow makes a weekly report by launching the pipeline we made in part 1, which takes data from Artificial Analysis and updates the table, and finally sends me an email about the changes that were made.
