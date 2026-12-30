# Kit recon: google-research/ple (read 2026-12-10)

Source: https://github.com/google-research/ple at HEAD (shallow clone). Dev dataset
`google/physical-engineerings-last-exam` (gated; HEAD sha 9ca4de83…, dev_set.yaml pins b3857a3f…,
eval/run.py uses the latest commit and records it).

## Protocol (docs/protocol.md, version 1)

One WebSocket connection per task; every frame is one JSON object, at most 16 MiB.

1. Evaluator → harness: `task` {protocol, session, instruction, workdir (/app), limits
   {agent_timeout_sec=21600, exec_timeout_sec=600, max_output_bytes=100000, max_write_bytes=10 MB},
   mcp_servers [{name, url, transport: streamable-http}]}.
2. Harness → evaluator requests (each has its own `id`, gets one `result` reply; at most 8 in flight):
   - `exec` {command, timeout_sec ≤600}: bash -c in the TASK container; fresh subshell each time;
     output head+tail-truncated past 100 KB; timeout → exit 124.
   - `read_file` / `write_file` (base64, ≤10 MB per call, `append` for bigger files).
   - `http` to an MCP server URL only (Streamable HTTP JSON-RPC; tool catalog can be ~500 KB / hundreds of tools).
3. One-way, no reply: `log`, `usage` {model, input/output/cache_read tokens}, `done` {final_message},
   `error` {message}.
4. Evaluator → harness `cancel` {reason: timeout}: in-flight requests fail with "cancelled"; the socket
   stays open ≤10 s for `done`.
- More than 20 malformed frames, a frame over 16 MiB, a crash or a closed socket ends the task (graded as is).
- Egress proxy closes connections idle for 30 min, so stream model calls. Requests that exhaust the task
  container's resources count against us.

## What the entry must contain (kit/README.md)

- `submission.yaml`: name, model_api, install (as root, 30 min, internet), serve (`{src}`, `$PORT`), env.
- `serve.py` (any language) that binds 0.0.0.0:$PORT within 120 s.
- `artifacts/` exported by `eval/run.py`.
- The kit does **not** check for `harness.py` or `LICENSE` (the brief says the Kaggle page requires them, so we
  will include them anyway).
- Build: debian:bookworm, uv + Node 22 + python3 + build-essential. Install everything under /opt/harness.
  2 GiB packed / 8 GiB unpacked. The repo with .git is capped at 1 GiB.
- Serve: uid 1000, read-only root, 2 CPU / 4 GB / 512 procs, 1 GB /tmp and $HOME.

## Architecture fact that shapes the design

Shell commands run in the **task container** (the project files, no network, unknown toolset), not in our
serve container. Libraries we install in /opt/harness (ifcopenshell, pint, pdfplumber…) are only in the
serve container. Options: (a) compute in the serve container and move files with read_file/write_file,
(b) push pure-Python wheels into the task container, or (c) use whatever the task image already has.
We decide after we inventory a few task images.

## Grading (docs/rules.md, eval/README.md)

- 12 `checks` (programmatic), 14 `rubric` (LLM judge), 3 `checks-judge` tasks.
- Constraint/objective tasks: per item `s = 0.4 p + 0.6 G O'` (p = fraction of constraints met, G = all hard
  constraints met, O' = normalized objective against a naive baseline).
- Judge: JUDGE_MODEL defaults to claude-opus-5-5 (via `<model>-judge` at standard effort).
- Deliverable paths are fixed per task (dev_set.yaml): often `…/output/submission.zip`, `solution.py`,
  `model.ifc`, or whole folders (`/filesystem/`, `/app/output/`, `/app/tools/.apps_data/`) for the
  12 MCP "world" tasks. final_message is graded for rubric tasks.
- Fair play: don't hard-code or branch on tasks, **don't inspect grading scripts** (tasks/*/tests),
  don't read artifacts at run time, artifacts must come from the submitted harness and model.

## Models (docs/models.md): 11 google-cloud ids

gemini-4-argon, gemini-4-carbon, gemini-4-neon, gemini-4-hydrogen, gemini-3.8-flash,
gemini-3.1-pro-preview, claude-opus-5-5, gpt-oss-120b, glm-5.2, gemma-4-26b, llama-4-maverick.
All of them are on OpenAI Chat Completions; Claude also has Anthropic Messages, Gemini also has the Gemini API.
- The default reasoning effort is the model's maximum (max for Claude/GLM, high for Gemini/gpt-oss), so pass it explicitly to control cost.
- Opus 5.5 returns 400 on temperature/top_p/top_k/budget_tokens/thinking disabled/forced tool_choice.
- Argon returns 400 on a thinkingBudget and accepts low/medium/high.
- Claude needs explicit cache_control breakpoints.

## Samples

minimal (single loop, no MCP, no streaming), plan-verify (planner/worker/verifier on Opus),
custom-openai (1800 lines: MCP direct or catalog with mcp_find/mcp_call, streaming, compaction,
deadline-aware retries, Responses API fallback), node-protocol, hermes-opus, pi-opus, agy-gemini, local-model.

## Local compute notes (this cloud container)

4 CPU, 15 GB RAM, ~61 GB free disk; dockerd can be started (root). The full dev set wants 6 CPU / 16.25 GB
per slot and about 17 GB per world image (12 tasks). So the checks tasks are probably fine here, but the world tasks
probably need a larger machine. The container is ephemeral (6-hour tasks vs. session reclaim).

## Update 2026-12-30

- Task images (e.g. wind-diaphragm-shear) are built `FROM python:3.12-slim` with poppler-utils, zip, jq, and
  ifcopenshell, ezdxf, pdfplumber, pymupdf, openpyxl, python-docx, reportlab, scipy, shapely, CoolProp,
  trimesh, pycel, matplotlib, networkx. So the agent's tools run in the task container as is; there is no need to ship wheels.
- Instructions tell the agent to write a complete first deliverable within ~100 steps and iterate in place.
- Dev model and judge: `google-cloud/gemini-3.8-flash`, served locally from a free AI Studio key via
  `tools/model_proxy` (LiteLLM). Judge = gemini-3.8-flash (Opus 5.5, Argon, Carbon and Neon are not available on free
  quota), so local rubric scores only approximate the official judge.
- This container's egress needs the proxy CA inside Docker builds: base images (debian:bookworm,
  python:3.12-slim) are re-tagged locally with the CA installed (scratchpad/cafix/patch.sh).
- **Free AI Studio tier is not viable (2026-12-30):** gemini-3.8-flash is capped at 20 requests/day
  (GenerateRequestsPerDayPerProjectPerModel-FreeTier = 20), and gemma-4-26b at 16,000 input tokens/minute.
  Argon, Carbon, Neon and 3.1-pro have no free quota. One agentic task needs hundreds of calls with
  20k–200k-token prompts. kit check status: submission.yaml, files, build and listen PASS; the model stage passed
  once, and smoke failed only because the quota and 503s ran out the 10-minute smoke clock.
- **OpenRouter free Gemma (2026-12-30):** `google/gemma-4-26b-a4b-it:free` is backed by Google AI Studio's free pool.
  2 of 8 tiny prompts succeeded; 0 of 4 at ~22k tokens (upstream 429). Account is free tier (50 req/day).
  Paid prices on OpenRouter (per M tokens, in/out): gemma-4-26b $0.045/$0.221, gpt-oss-120b $0.09/$0.36,
  gemini-3.8-flash $0.75/$3.75.
