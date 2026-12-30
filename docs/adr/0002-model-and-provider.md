# ADR 0002: Model `google-cloud/gemma-4-26b`, developed on Sybil's free preview

- **Status:** accepted (2026-12-30)
- **Context:** the budget is zero, and the owner works from a phone only. Artifacts must come from the declared
  `google-cloud/<id>` model; locally, any proxy serving the same model name is allowed (docs/models.md).
- **Alternatives tried (with evidence):**
  - Gemini 3.8 Flash, AI Studio free tier: 20 requests/day. Rejected.
  - Gemma on the AI Studio free tier: 16k tokens/min, while one step is 20k–200k tokens. Rejected.
  - Gemma on OpenRouter's free tier: 0 of 4 task-size prompts succeeded (upstream 429). Rejected.
  - A local Ollama model in this container: no GPU, 15 GB RAM, which is too slow and too small. Rejected.
  - gpt-oss-120b on Sybil: about 75% of turns came back empty (a tool-call parsing problem). Rejected.
  - Gemma 4 26B on Sybil: 4 of 4 usable. **Chosen.**
- **Decision:** declare `google-cloud/gemma-4-26b`, and serve it locally from Sybil through
  `tools/model_proxy/passthrough.py`.
- **Consequences:** this is the cheapest official model, which suits the score-vs-cost ranking but is a weaker
  reasoner. Free use ends 2027-01-01 17:00 UTC and is capped at 5M input tokens per 24 h, so only a few dev
  tasks can be run.
- **Risks:** Sybil may store prompts from free requests (privacy). The free window is short, and the
  provider's quantization or serving may differ from Google's gateway.
