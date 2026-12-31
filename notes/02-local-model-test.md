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

## Before/after: `SHORTEN_EVERY=1` vs `10` (same task, same model)
The "after" server ran with `-np 1 --cache-ram 0 -c 49152`. Its memory held flat at 8.8 GB for 100 minutes
(logged every minute), so the out-of-memory problem was fixed. Both runs are compared over their first
21 model calls:

| | Cache breaks | Tokens re-read | Prompt-reading time | Mean context | Peak context |
|---|---|---|---|---|---|
| every turn (before) | 5 | 53,858 | 56.4 min | 12,149 | 17,436 |
| every 10 (after) | **1** | **15,963 (−70%)** | **14.4 min (−74%)** | 11,425 | 14,033 |

Over the whole run, batches happened at 20, 30 and 40 tool calls, with exactly one cache break each.
**Caveats:**
- These are two different runs; the model chose different actions, so context sizes aren't directly
  comparable.
- The server setup also changed (one slot, no RAM cache).
- One run each, so there is no measure of variance.
The cache-break count follows directly from the code, so it is reliable. The time saving is indicative.

## Behaviour of the weak model (Qwen3-4B; does not predict Gemma)
- 47 model actions, no harness errors. Stopped by the test's own 100-minute limit.
- It **never read a saved file** (0 of 47 actions) and re-ran the same `unzip -p` 20 times.
- The checkpoint fired at 40, but it **wrote no deliverable** afterwards.
- So the "grep the saved file" hint and the checkpoint did not change this model's behaviour. Gemma 26B
  may differ; the real run will tell.

## Analysis pitfall found
The trajectory records the harness's own saves (`mkdir`, `write_file` to `/tmp/work/out`) as tool calls:
15 of 62 entries in this run. Count model actions separately when analysing trajectories (run 5's 144
predates the saves, so it is unaffected).
