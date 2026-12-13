# Part 6: corrections after Youssef's review

In this part, I'll explain the work and corrections I've made after Youssef's review.

I've switched to low reasoning for each model (GLM-5.3-Flash excepted, which only has one variant but doesn't affect the comparison). I've also added a monthly cost column for 1M tickets in the table, so after updating the table, we'll select Haiku for scenario A: GPT-6 Luna costs the same, but Haiku is more intelligent and has a higher output speed.

For scenario B, as discussed, we can extract text from a PDF. 200 pages is around 120k tokens in input and around 2,000 tokens in output. After calculating the cost with each model, I also used the Legal Index on Artificial Analysis to measure the quality and performance on legal tasks. Gemini 4 Neon would be the best option for this scenario.

For scenario C, with the updated low-reasoning table, we'll switch to GLM-5.3-Flash because it's more intelligent. GLM-5.3-Flash has 320B total parameters but only 18B active per token, which makes it cheap to run. In FP8 its weights take approximately 320 GB of GPU memory, so it would need around 4×H200 (141 GB each) or 8×H100 (80 GB each) GPUs.

In `server.py`, `recommend_model` only looked at `output_tokens_per_second` to measure speed, so a model that writes fast but waits a long time before its first token could still be recommended for chat. I added a latency criterion based on `time_to_first_token_s` and gave it the biggest weight for `low_latency_chat`, because that's the wait the user actually feels in a conversation. The other use cases keep a small latency weight, since they run in batches.

Dense retrieval (55%) scores below hybrid (70%), but this should be put in context. We used `potion-base-8M`, a very small static embedding model (8M parameters) chosen because it runs locally without a GPU; a larger embedding model would likely do better. I also checked whether exact model names favour BM25: 7 of the 20 questions contain one, and on those dense actually did slightly better (5/7 vs 4/7). BM25's advantage came from the 13 other questions, where the wording matches the documents closely. With only 20 questions, these differences are small and could change with a larger test set.

I opened both scripts of the mcp-builder skill. `connections.py` only opens a connection to an MCP server, either by launching the command I give it or by connecting to a URL I give it; it reads and writes no files. `evaluation.py` reads an XML file of test questions, calls the Anthropic API (so it needs my API key and costs money), and lets Claude call the MCP server's tools in a loop without asking for confirmation. That is safe here because my server is read-only, but it would be risky with a server that can write or delete data.

For the "should not trigger" test, I redid it in a new Claude Code conversation. I asked "What is a context window?", and Claude answered with its own knowledge without loading the `model-advisor` skill. This shows the skill's description is specific enough.

![Should-not-trigger test: "What is a context window?" answered without the model-advisor skill](images/part6-should-not-trigger.webp)

I also fixed the API. In the RAG API, `k` is now limited to between 1 and 10, so a request can't ask for hundreds of chunks. `/pipeline/run` now needs a secret token in the `X-Token` header, read from `.env`, because it calls the Artificial Analysis API, which has a daily quota. I added `ANTHROPIC_API_KEY` and this new `PIPELINE_TOKEN` to `.env.example`.

To start everything with one command on any OS, I added a `docker-compose.yml` that runs n8n, the RAG API and the MCP server together with `docker compose up`. Inside Docker, n8n reaches the other services by name, and the weekly report sends the token in its HTTP Request node.

Finally, n8n's Claude calls weren't logged, because n8n called Anthropic directly. They now go through a relay endpoint in my API, which forwards each call to Anthropic and logs its model, tokens, cost and latency in `logs/llm_calls.jsonl`, like the RAG calls. I tested it from the n8n chat, and the calls appear in the log with `"source": "n8n"`. New tests also check the `k` limits, the token and the relay.
