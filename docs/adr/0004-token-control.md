# ADR 0004: Cap tool results and shorten old ones after every turn

- **Status:** accepted (2026-12-31). Decided by the owner; implemented together.
- **Context:** the first Gemma run used 4.1M input tokens in 71 steps and hit the free 5M/24 h cap before
  writing a deliverable. Every tool result is re-sent on every later model call, so a 5k-token `cat` at
  step 11 cost about 300k tokens over the run.
- **Finding:** `serve.py` already had both mechanisms: a 30,000-character cap, and shortening of results
  older than the newest 12. But the shortening ran only inside `compact()`, which triggers at 80k prompt
  tokens. The run reached that only at the very end, so it almost never ran. A feature whose trigger
  condition is never met does nothing.
- **Alternatives** (estimated by replaying the recorded run): (a) cap at 2k tokens, 30% saved; (b) shorten
  results after 10 turns, 55%; (c) summarise at 40k, 43%, but summaries can lose exact numbers;
  (a)+(b), 65%. For running (b) every turn, the options were: lower the compaction threshold (this also
  triggers summarising calls too often); always run `compact()` (same problem); or move only the
  shortening step to every turn.
- **Decision:** (a)+(b). `RESULT_CAP_CHARS=8000` (about 2k tokens) caps each result as it arrives, and
  `drop_old_results()` runs after every tool turn, keeping the newest `KEEP_RECENT_RESULTS=10` results
  whole. Summarising stays at 80k. Both values can be changed with environment variables. We added a
  separate constant because `TOOL_RESULT_CHARS` also limits `mcp_find` output, and lowering it would hide
  MCP tools.
- **Success criterion (set by the owner):** a full dev task in under 2M input tokens.
- **Consequences:** the model forgets old outputs and may rerun commands. The 65% estimate assumes it
  takes the same actions as before, which it won't, so it must be confirmed by a real run.
  `/tmp/work/checklist.md` serves as durable notes.
- **Risks:** shortening an old message changes the conversation prefix, so the provider's prompt cache
  misses from that point on. Each turn's cut lands about 10 results back, so most of the prefix stays
  cached.
