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
- (none yet)

### 4. Concepts independently implemented
- (none yet)

### 5. Engineering decisions and reasoning (owner's part)
- Chose option B (improve token efficiency before spending the remaining budget): measure and
  fix before re-running. Good judgment: don't spend scarce resources repeating a known failure.
- Chose a zero-budget path. This constraint drove every later decision: model, provider, scope.
- Picked Sybil after finding it, and asked for a check that it was "true and secure" before using
  it. That is good practice: verify a third-party service before sending it data.
- Asked "why not use Gemma if gpt-oss has those quirks?" This is the right instinct (when a
  dependency misbehaves, evaluate an alternative), although the switch had already been made.

### 6. Debugging lessons (observed, Claude-led)
- **Symptom:** the harness finished in 7 s with no output. **Root cause:** the model returned empty
  turns, which is a known problem with gpt-oss tool calls on some hosts. It was made worse by the
  LiteLLM proxy's stream conversion. **Evidence:** the same request gave 4/5 usable replies direct
  and 1/5 through the proxy, and Gemma gave 4/4. **Lesson:** compare the system with and without
  each component to locate a fault.
- **Symptom:** the smoke test failed. **Root cause:** not the harness; the free tier's 503s and
  retries used up the 10-minute task clock.

### 7. Tools and commands seen
- `git` (commit, push, branch), `curl` (HTTP status codes 200/401/429/503), `docker`
  (build, run, ps, logs, exec), `uv` (Python environments).

### 8. Mistakes and misconceptions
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
