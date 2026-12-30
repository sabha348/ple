# ADR 0003: Replace the LiteLLM dev proxy with a pass-through proxy

- **Status:** accepted (2026-12-30)
- **Context:** the kit expects a local proxy that serves google-cloud model names. LiteLLM converts requests
  and streams between provider formats.
- **Problem:** through LiteLLM, gpt-oss gave 1 of 5 usable streamed replies, against 4 of 5 when called direct.
  The conversion layer was losing tool calls.
- **Alternatives:** debug LiteLLM's provider adapter; call the provider directly from the harness (this
  breaks the kit's model check and egress rules); write a ~100-line proxy that only renames the model
  and forwards bytes.
- **Decision:** use a pass-through proxy (aiohttp), which behaves like the evaluation gateway.
- **Consequences:** fewer moving parts, and requests arrive as the harness sent them. We lose LiteLLM's
  built-in retries, so the harness's own retries must handle provider errors.
- **Risks:** the proxy is dev-only code with no tests; a bug there could look like a harness bug.
