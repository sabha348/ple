# Engineering Learning Log

Honest record of what the owner has been exposed to, understood, explained and implemented.
Levels: 0 cannot explain · 1 understands with assistance · 2 explains independently ·
3 implements independently · 4 transfers to unfamiliar problems and defends decisions.
Watching Claude do something is **exposure**, not a level.

## 2026-12-30: Project start (PLE agent harness)

### 1. Concepts introduced (exposure only, not yet assessed)
- Agent harness: a program that loops "ask model → run the tool it asks for → send back the
  result" until the task is done.
- WebSocket protocol: one long-lived connection carrying JSON messages both ways
  (task → exec/read/write requests → results → done).
- API rate limits and quotas: requests per day, tokens per minute, tokens per day.
- Prompt caching: re-sent conversation prefixes are cheaper (95% of our first task's input was cached).
- Proxies: the kit's egress proxy, this environment's network proxy that injects keys, and our
  local model proxy.
- Docker images vs containers; a CA certificate and why TLS failed inside Docker.

### 2. Concepts understood with assistance
- Context re-sending: each model call re-sends the whole conversation, so tokens go mostly to context.
  Stated this independently on 2026-12-30 (first step toward level 2).
- Root cause of the 0 score: identified "save results as you go". Needs refining: the grader only reads
  the deliverable files, so intermediate saves don't score.

### 3. Concepts independently explained
- **Trigger-condition bug (2026-12-31):** explained unprompted why the existing "shorten old results"
  code saved nothing: it only ran when the prompt exceeded 80k, which almost never happened. Level 2.
- **Cost of a result = size × number of later re-sends:** applied it correctly (estimated 355k vs ~300k
  actual; the method was right, the count off by one range). Level 2.

- **Symptom vs contributing factor vs root cause (2026-12-31):** classified five pieces of run-5 evidence
  without help. 4 of 5 matched; picked the right root cause (the model ignored an instruction the
  harness never enforced). Level 2 for this classification task; not yet shown on a new problem.

- **Completion-gate root cause (2027-01-01):** identified "harness accepts done without checking" as the
  root cause without hints; designed check-and-send-back. Level 2.
- **Tool contract design (2027-01-01):** asked "why does the model put the file there? the model should hand
  it over and the harness should place it", unprompted. That is an explicit tool contract, better than the
  rescue idea Claude offered. First independent architectural proposal, and it is in the code
  (ADR 0008). Level 2–3 for design; implementation was Claude's.
- Misconception fixed: thought reading the path from the instruction was special-casing "because the path
  contains slashes". The real test is whether the same code behaves the same on unseen tasks.

### 4. Concepts independently implemented
- (none yet)

### 5. Engineering decisions and reasoning (owner's part)
- **Token control design (ADR 0004):** chose cap + shorten-every-turn, and rejected "always compact"
  because summarising risks losing information (connected this to the earlier risk analysis). Set the
  success criterion: under 2M tokens per task. Converted 2k tokens to 8,000 characters correctly.
- Chose option B (improve token efficiency before spending the remaining budget): measure and
  fix before re-running. Good judgment: don't spend scarce resources repeating a known failure.
- Chose a zero-budget path. This constraint drove every later decision: model, provider, scope.
- Picked Sybil after finding it, and asked for a check that it was "true and secure" before using
  it. That is good practice: verify a third-party service before sending it data.
- Asked "why not use Gemma if gpt-oss has those quirks?" This is the right instinct (when a
  dependency misbehaves, evaluate an alternative), although the switch had already been made.

### 6. Debugging lessons (observed, Claude-led)
- **A failing test can be wrong itself:** a new test expected every result to be 1,002 characters, but
  the label `"10:"` is longer than `"9:"`. The fix was to the test, not the code. Always check which
  side is wrong before "fixing".
- **Shared constants have hidden users:** `TOOL_RESULT_CHARS` also limited MCP tool search. Search for
  every use (`grep -n NAME`) before changing a shared value.
- **Symptom:** the harness finished in 7 s with no output. **Root cause:** the model returned empty
  turns, which is a known problem with gpt-oss tool calls on some hosts. It was made worse by the
  LiteLLM proxy's stream conversion. **Evidence:** the same request gave 4/5 usable replies direct
  and 1/5 through the proxy, and Gemma gave 4/4. **Lesson:** compare the system with and without
  each component to locate a fault.
- **Symptom:** the smoke test failed. **Root cause:** not the harness; the free tier's 503s and
  retries used up the 10-minute task clock.

### 7. Tools and commands seen
- Test double: a fake model server to test the whole system for free (`tools/fake_model`); `--no-export`
  to keep test output out of the submission; `uptime` to detect a machine restart.
- `git` (commit, push, branch), `curl` (HTTP status codes 200/401/429/503), `docker`
  (build, run, ps, logs, exec), `uv` (Python environments).

### 8. Mistakes and misconceptions
- **Attribution without evidence (run 6, 2027-01-01):** credited "capping and grepping" for the improvement.
  But capping was already in run 5, and the model grepped saved files 0 times. Habit: check each claimed
  cause against the logs before accepting it. Also: four changes at once plus one run each means no single
  cause can be identified.
- Did not yet know how to separate "harness problem" from "model problem". Method shown: verify each side
  independently (file integrity and hand-over log vs the task's own stated requirements).
- **Hypothesis not checked against the exact evidence (2026-12-31):** blamed the 12 extra characters on
  "an extra newline each time", but that predicts 1–2 characters, not 12. The real cause was the
  `exit code 0` line (11 characters + newline), and it was a test bug, not a harness bug. The proposed fix
  would have changed correct code. Habit to build: ask what number your hypothesis predicts. (Correctly
  judged that the saved file had everything the model needed.)
- Python slicing: read `results[:-12]` as "keep the last 12". The effect is right, but the slice
  itself selects everything *except* the last 12 (the ones to shorten). Practise slices.
- Agent-loop trace (2026-12-30): answered "model called once". The loop calls the model once per turn
  (3 times in the exercise). `continue` restarts the loop. Revisit with a hint.
- Expected that a "free model" could be run for free anywhere. In fact free tiers are bounded by
  request/token quotas, and running models locally needs hardware (a GPU, enough memory).

### 9. Remaining weaknesses (to work on)
- Python code reading (self-assessed ~1/3).
- Not yet read any part of `serve.py`.

### 10. Recommended next exercises
- Code investigation: trace one tool call through `serve.py`'s main loop (`Agent.run`) and explain
  it back.
- Predict what the harness does when the model returns an empty reply, then check against the code.
