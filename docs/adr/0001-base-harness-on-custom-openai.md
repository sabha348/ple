# ADR 0001: Base the harness on the kit's `custom-openai` sample

- **Status:** accepted (2026-12-30)
- **Context:** we need a harness that speaks the WebSocket protocol, calls the model and runs tools in the
  task container. 12 of 29 dev tasks expose tools over MCP, so MCP support is needed.
- **Alternatives:** `minimal` (~250 lines, no MCP, no streaming, no context compaction);
  `plan-verify` (three roles, no MCP); adapters for existing agents (Hermes, Pi, Antigravity), which bring
  large dependencies and less control; writing a harness from scratch.
- **Decision:** start from `custom-openai` unchanged as the baseline, then change one thing at a time.
- **Consequences:** MCP support, streaming, retries and compaction come for free. The cost is an
  1,800-line file the owner has to learn to read.
- **Risks:** we inherit behaviour we don't yet understand. This is mitigated by reading the code before changing it.
