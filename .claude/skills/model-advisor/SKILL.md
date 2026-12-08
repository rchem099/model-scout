---
name: model-advisor
description: Recommends which LLM / AI model to use for a project, from the Model Scout data (MCP tools list_models, compare_models, recommend_model). ALWAYS use this skill instead of answering from memory whenever the user asks which model to choose, use or recommend, or compares models on price, speed, quality, context window, PDF or image support, budget, volume, privacy, on-premise or self-hosting (data must not leave the client's servers). Also triggers in French - "quel modèle", "tu recommandes quoi", "choisir un LLM", "contrats PDF", "les données ne doivent pas quitter ses serveurs", "budget", "comparer des modèles". Do not use for general explanations of how LLMs work or unrelated coding tasks.
allowed-tools: mcp__model-scout__list_models, mcp__model-scout__compare_models, mcp__model-scout__recommend_model
---

# Model advisor

Help the user pick a model from the Model Scout table. Base every claim on the tool results, never on memory.

## 1. Understand the need
Find these from the user's message. Ask only for what is missing and matters (at most 2 questions):
- **Task**: what the model will do.
- **Volume**: requests per day or month.
- **Budget**: max cost per month, or per 1M tokens.
- **Inputs**: text only, or images, PDF, audio?
- **Document size**: pages or tokens per request.
- **Privacy**: may data leave the client's servers?

## 2. Translate it into tool parameters
| User says | Parameter |
|---|---|
| many simple requests, tight budget | `use_case: "high_volume_cheap"` |
| hard analysis, quality first | `use_case: "complex_reasoning"` |
| live chat, must feel instant | `use_case: "low_latency_chat"` |
| "data must not leave our servers", on-premise, self-hosted | `must_be_open_weights: true` |
| scanned documents, PDF files | `needs_input_types: ["pdf"]` |
| N pages per document | `min_context_window`: about 600 tokens per page × N, plus 20% margin |

## 3. Get the data
1. Call `recommend_model` with those parameters.
2. If no model is left, say which filter removed them (the `filtered_out` field) and propose relaxing one constraint.
3. Call `compare_models` on the top 2 or 3 to show the trade-offs.

## 4. Estimate the monthly cost
monthly cost = requests per month × (input tokens × input price + output tokens × output price) / 1,000,000
Show the numbers you used.

## 5. Answer in this format
- **Recommendation**: one model, in one sentence.
- **Why**: 2–4 reasons with numbers from the tools.
- **Runner-up**: the alternative and when to prefer it.
- **Estimated cost**: per month, with the formula.
- **Caveats**: benchmark scores are averages; test on real examples before deciding. Give the data date (`data_date`).

## If the MCP server is not available
Say that the `model-scout` server is not connected and how to check it (`claude mcp list`). Do not guess the numbers.