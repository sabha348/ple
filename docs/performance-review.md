# Engineering Performance Review: PLE agent harness (2026-12-30 to 2027-01-01)

Rules used: scores reflect what the owner **demonstrated** (explained, designed, implemented), not what they
watched Claude do. 0 cannot explain · 1 understands with assistance · 2 explains independently ·
3 implements independently · 4 transfers to unfamiliar problems and defends decisions.

---

## A. Project quality

| Area | Assessment |
|---|---|
| **Functional correctness** | The harness passes every `kit check` stage ("ready to submit") and, in run 6, delivered an intact deliverable at the graded path, handed over with `submit_deliverable`. The score on the one task run is still 0: the grader found the content not gradable (identical workbooks for three plants). The harness's job works; the model's output quality does not yet. |
| **Architecture** | Sound and small: the kit's `custom-openai` sample plus five focused layers (result cap and shortening, saved results, checkpoint, completion gate, hand-over tool). Each is documented in an ADR (0001–0008) with alternatives and risks. Nothing in it is specific to a task. |
| **Code quality** | The changes are small, commented and configurable through environment variables. The base file is still 1,900 lines inherited from the sample, and only the parts we touched are well understood. |
| **Testing** | Good for a prototype: 37 unit tests (some run real shell commands), a scripted fake model with 8 end-to-end checks through the real evaluator, and two local-model tests. Tests caught two test bugs and one near-miss side effect (`TOOL_RESULT_CHARS`). There is no test of output quality, and none can be done without a capable model. |
| **Reliability** | Much improved: reruns become cheap greps, checkpoints force building, the gate catches false "done", and the hand-over removes path confusion. **Still open:** a run cut off by a token or time limit before the model builds anything scores 0. Repeated reads are still high (the same extraction ran 24 times in run 6). |
| **Security** | Keys are never in the repo (proxy-injected); the test entry with a local model is kept outside the repo; `--no-export` keeps fake and local output out of `artifacts/`. Shell paths in harness commands are quoted. The dev proxy is local-only and untested. |
| **Performance / cost** | Input tokens fell from 5.3M (run 5) to 3.8M (run 6) on one task, still far above the 2M target. Prompt caching is measured: batching the shortening cuts cache re-reads by 70% locally (`SHORTEN_EVERY`, off by default because Sybil counts cached tokens). |
| **Documentation** | Strong: ADRs, a runbook, experiment log, notes on every run, and a learning log. |
| **Deployment** | Builds and runs in the official evaluator; reproducible from a commit. Operating it locally needed a runbook because the cloud machine is recycled when idle. |
| **Evaluation results** | 6 real runs on one dev task (of 29); 1 usable artifact; score 0. Far too small a sample to estimate the harness's dev-set score, and no cross-model or budget sweeps (no free tokens). |

**Before production use, this would need:** evaluation on many tasks, with variance measured; cost
control that provably fits a budget; a harness-level guard for cut-off runs (for example, write-early
enforcement); handling of content quality (self-checks against the task's stated requirements); tests of
the 12 MCP tasks with a real model; and a proper review of the inherited 1,900-line base file.
This is a **competition prototype**, not a production service.

---

## B. Your engineering capability

| Capability | Score | Evidence |
|---|---|---|
| **Problem decomposition** | 2 | Separated "what the harness controls" from "what the model controls" when defining the local test's success criterion, once prompted to make it testable. |
| **Technical decision-making** | 2 | Chose to improve efficiency before spending scarce tokens (option B); chose cap plus shorten, and rejected "always compact" because summarising loses information; picked `SHORTEN_EVERY=1` for Sybil; traded a clean experiment for success on the last attempt, and understood the cost once asked. |
| **Python and programming comprehension** | 1 | Read a simplified loop with help; a trace exercise needed two attempts (`continue`, calls per turn); misread a slice (`results[:-12]`). The `next_step` reading exercise was not attempted. Self-assessed 1/3 at the start, and that still looks accurate. |
| **Code implementation** | 0–1 | No code written yourself in this project. All implementation was Claude's. This is the biggest gap to close. |
| **Debugging** | 2 (root cause) / 1 (hypotheses) | Independently explained why the existing shortening never ran (the trigger condition), and identified "harness accepted done without checking" as the root cause. But the "extra newline" hypothesis didn't explain the exact evidence (12 characters), and the run-6 attribution named causes the logs contradict. |
| **Architecture** | 2, approaching 3 in design | Proposed the hand-over tool unprompted ("the model hands it over, the harness puts it in the folder"), a better design than the one offered. Also designed saved files plus the checkpoint. Implementation was not yours, so it isn't a 3. |
| **Testing** | 1 | Understood why the fake model can't replace a real one, and what each test proves, with guidance. Did not yet identify edge cases or write test cases yourself. |
| **Backend engineering** | 1 | Exposure to WebSocket protocols, proxies, auth keys, retries and rate limits; explained none of them independently yet. |
| **AI engineering** | 2 | Explained that context re-sending dominates token cost, estimated a result's lifetime cost (size × re-sends), understood prompt-cache trade-offs and that "an instruction is a request; code enforces", and asked "how can we trust the model?", the right question. |
| **Infrastructure** | 1 | Saw Docker, out-of-memory kills, machine recycling, CPU-specific builds and TLS certificates diagnosed, and understood the explanations. Has not operated any of it yourself. |
| **Communication** | 1–2 | Answers were short and mostly to the point, and questions were sharp. The stakeholder-explanation exercise was not attempted, and written explanations were a sentence or two. The writeup is the chance to show level 2 here. |

### Strongest capabilities
1. **System-level design instinct.** You repeatedly asked the question that moved the design forward:
   "why not Gemma if gpt-oss has quirks?", "shouldn't the harness put it there?", "how can we trust
   the model?", "can't we test with a local model?". The hand-over tool is now in the submitted code
   because of you.
2. **Root-cause thinking.** Twice you found the real root cause (the trigger condition, the missing
   check) rather than the symptom.

### Weakest capabilities
1. **Writing and reading code.** Nothing implemented independently; slice and loop reading still shaky.
2. **Checking claims against evidence.** Hypotheses and attributions were sometimes accepted without
   testing what they predict (the 12 characters; "capping and grepping").
3. **Testing yourself:** identifying edge cases and writing tests.

### Next skills to develop (in order)
1. **Implement one small function yourself**, for example `deliverable_paths()` (10 lines, regex) from
   its tests. Then run the tests and fix failures without help.
2. **Finish the `next_step` reading exercise**, and trace one full tool call through `serve.py`.
3. **Hypothesis habit:** for every suspected cause, write down "if this is true, I expect to see X", then
   check the logs.
4. **Write a test before the code** for the next small change (name three edge cases first).
