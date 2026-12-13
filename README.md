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

## Part 3: MCP server

Read-only MCP server over the Part 1 table (`mcp_server/server.py`), stdio transport.

| tool | what it does |
|---|---|
| list_models | list and filter models |
| compare_models | 2–5 models side by side, best on each criterion |
| recommend_model | use case + constraints → ranked models with reasons |

### Use it in Claude Code
The server is declared in `.mcp.json`, so it is available when you run `claude` in this folder.
Check with `claude mcp list`. Test it alone with `mcp dev mcp_server/server.py`.

Tests: `python -m pytest tests -q` (on a small fake table).

Notes:
- Written for `mcp` 2.x, where `FastMCP` is called `MCPServer`.
- Install with `pip install --only-binary=cryptography "mcp[cli]"` on an Intel Mac with Python 3.14
  (the newest `cryptography` has no prebuilt version there).
- Every tool is marked read-only (`read_only_hint`).

Notes: [docs/part3-notes.md](docs/part3-notes.md)

## Part 4: Claude Code skills

Skills live in `.claude/skills/` and load automatically when you run `claude` in this folder.

- `model-advisor` (mine): guides Claude through choosing a model, using the Part 3 MCP tools.
- `mcp-builder`: from https://github.com/anthropics/skills/tree/main/skills/mcp-builder, checked before install (see docs).

Trigger tests, safety check and my checklist: [docs/part4-skills.md](docs/part4-skills.md)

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

Without Docker, open 3 terminals instead:

```bash
n8n start                                                   # n8n on http://localhost:5678 (Node 22)
python -m mcp_server.server --http                          # MCP server over HTTP on :8001
uvicorn rag.api:app --port 8000                             # RAG API + /pipeline/run on :8000
```

The MCP server is the same as in Part 3, with two transports: stdio for Claude Code, Streamable HTTP for n8n. Without Docker, use `127.0.0.1` instead of `localhost` in n8n (Node resolves `localhost` to IPv6, where the servers don't listen).

**n8n settings:**
- The weekly report's HTTP Request node must send the header `X-Token` with the `PIPELINE_TOKEN` from `.env`, or `/pipeline/run` answers 401.
- So that n8n's Claude calls are logged like ours, set the Anthropic credential's base URL to the RAG API (`http://api:8000` with Docker, `http://127.0.0.1:8000` without). The API relays each call to Anthropic and writes its model, tokens, cost and latency to `logs/llm_calls.jsonl`, with `"source": "n8n"`.

### What does every node do

**1. Workflow 1: Chat agent**

- **When chat message received** is the trigger: it starts the workflow each time a message is sent in the chat.
- **AI Agent** reads the question, chooses which tools to call, and writes the answer.
- **Anthropic Chat Model** is the LLM behind the agent (claude-haiku-5-5).
- **Simple Memory** keeps the last 10 messages, so the agent understands follow-up questions.
- **Model-scout** is the MCP client: it connects to the Part 3 MCP server over HTTP to get prices, scores and recommendations.
- **search_model_docs** is an HTTP tool: it calls the Part 2 RAG API to answer documentation questions, with sources.

![Chat agent workflow](docs/images/n8n-chat-workflow.png)

**2. Workflow 2: Weekly report**

- **Schedule Trigger** starts the workflow every Monday at 9am.
- **HTTP Request** calls the API to re-run the Part 1 pipeline and get the list of changes.
- **Code in JavaScript** turns that list into an email subject and text.
- **Send email** sends the report to my Gmail inbox over SMTP.

![Weekly report workflow](docs/images/n8n-weekly-workflow.png)

Test conversations and the email: [docs/part5-notes.md](docs/part5-notes.md)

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

Dans cette partie, j'ai pratiqué l'importation des skills, j ai importé un mcp-builder depuis la librairie des skills de claude afin d'ameliorer ce que j ai realise dans la partie 3 (C'est un guide pour construire de bons serveurs MCP, en Python ou en TypeScript. Quand tu demandes à Claude Code de créer ou d'améliorer un serveur MCP, il charge ce skill). j ai su que la source est sur car il s'agit d un librairie officielle d'anthropic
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
