# ADR 0006: Make the shortening interval configurable (`SHORTEN_EVERY`, default 1)

- **Status:** accepted (2026-12-31). The default was chosen by the owner.
- **Context:** the local-model test (`notes/02-local-model-test.md`) measured that shortening one old
  result every turn breaks the prompt cache on that turn: llama.cpp reused only 38–46% of the previous
  prompt, against 100% before results started leaving the window.
- **Analysis (owner, with numbers added):** over 40 turns, shortening every turn means about 28 cache
  breaks; every 10 turns, about 4. The cost is a larger context between batches, up to about 20k extra
  tokens at the peak.
- **The trade-off depends on billing:** Sybil's free cap appears to count cached tokens too (run 5: 5.3M
  counted, 4.6M of them cached), so shortening every turn sends the fewest counted tokens. Where cached
  tokens are discounted, as on most paid gateways (we have not verified this for Gemma on Google's
  gateway), batching may cost less. Locally, cache misses cost minutes of CPU time.
- **Decision:** `SHORTEN_EVERY` (tool calls between shortenings) defaults to 1, today's behaviour, which is
  budget-safe for the Sybil run. It reuses `crossed()`, so a turn with several tool calls can't skip a
  batch.
- **Next:** a local before/after measurement with `SHORTEN_EVERY=10` (cache reuse and context size).
