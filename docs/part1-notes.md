# Part 1: scenario choices

## A. 1M short tickets per month, small budget

We have 1M tickets and a limited budget, so we're looking for the least expensive model, either Haiku 5.5 or GPT-6. We'll choose Haiku 5.5 for a faster response.

## B. 200-page contracts with cited clauses

Only Gemini takes PDF as input. We choose Gemini 4 Neon for the highest IQ among the selected models in the table.

## C. Bank: data must never leave its servers

We're looking for open-weight models (they permit using the models locally without an external API, and commercial use is permitted under the license) with a high IQ: DeepSeek-V4-1-Flash-1017.

## What I learned

In this part, I had the opportunity to study AI models I had never used, and to learn more about AI models that are common to me. I did a comparison between 11 models, among which 5 are open-weight. The comparison was based on speed, IQ and role. I built a pipeline to keep the table updated and make sure it is correct.

## Sources used

- Artificial Analysis (intelligence, speed, latency, prices): https://artificialanalysis.ai/
- Artificial Analysis API: https://artificialanalysis.ai/api/v2/language/models/free
- Claude Opus 5.5: https://platform.claude.com/docs/en/models/opus-5-5/overview
- Claude Haiku 5.5: https://platform.claude.com/docs/en/models/haiku-5-5/overview
- GPT-6.2 Astra: https://developers.openai.com/api/docs/models/gpt-6.2-astra
- GPT-6 Luna: https://developers.openai.com/api/docs/models/gpt-6-luna
- Gemini 4 Neon: https://aistudio.google.com/docs/models/gemini-4-neon
- Gemini 3.8 Flash: https://aistudio.google.com/docs/models/gemini-3.8-flash
- DeepSeek V4.1 Flash (1017): https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017
- DeepSeek V4 Pro (0813): https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813
- GLM-5.3: https://docs.z.ai/guides/llm/glm-5.3
- GLM-5.3-Flash: https://docs.z.ai/guides/vlm/glm-5.3-flash
- Mistral Large 4: https://docs.mistral.ai/models/mistral-large-4-0
- Mistral Large 4 (open weights): https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B
