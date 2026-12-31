# Local small-model stability test (2026-12-31)

**Question (owner's):** does the harness work as expected even when the model is weak? Target: stay stable
for 40+ tool calls. The test entry is outside the repo (`model_api: openai-compatible/qwen3-4b`,
`COMPACT_AT_TOKENS=40000`). The model was Qwen3-4B-Instruct-2507 Q4_K_M on llama.cpp `llama-server`,
CPU only (4 cores, 15 GB). The run used `--no-export`. A local model can never produce artifacts; the
competition accepts only `google-cloud/<id>` (kit docs/models.md, "Your own model").

## Result: harness stable for 30 tool calls; the test ended when the model server ran out of memory
- 30 tool calls in 78 minutes, with no harness crash or protocol error.
- Long results were saved to `/tmp/work/out` (8+ files). Old results were shortened 5 times.
- Context stayed at about 15–17k tokens instead of growing (run 4 on Gemma grew to 83k).
- The checkpoint (40 calls) and summarising (40k tokens) were not reached. The checkpoint passed in the
  fake-model test.
- **End:** the Linux out-of-memory killer stopped `llama-server` at 13.7 GB resident. The harness then
  got "could not connect" and ended with an error (NonZeroAgentExitCodeError, 4,672 s). **Root cause:**
  the model server's setup (several slots and its in-RAM prompt cache on top of a 64k context), not the
  harness. To retry: `-np 1 --cache-ram 0`, or a smaller `-c`.

## Finding: shortening old results breaks the prompt cache
llama-server's `f_keep` (the share of the previous prompt it could reuse) was 1.000 for calls 1–12. Once
results started leaving the 10-result window, it fell to 0.38–0.46 on every call that shortened a result:
editing a message about 10 results back invalidates everything after it. One such call re-read 10,089
tokens (12.6 minutes on this CPU). ADR 0004 predicted this risk; this test measured it. It costs latency
everywhere, and money wherever cached tokens are cheaper (the competition ranks score against cost).
Candidate fix: shorten in batches every N turns, giving one cache break per N turns instead of one per turn.

## Other observations
- CPU speed fell as context grew: prompt reading dropped from 45 to 13 tokens/s, and writing from
  7.6 to 0.9 tokens/s at about 17k tokens. That's fine for a smoke test, far too slow for real runs.
- The cloud machine is recycled when the session is idle (seen with `uptime`), which stops Docker and
  every background server. See `notes/runbook.md`.
